package com.jarvis.genesis

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.Image
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.IBinder
import android.os.SystemClock
import android.util.Base64
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.util.UUID
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.atomic.AtomicBoolean

/**
 * User-consented Android screen sharing. A persistent foreground notification and Android's
 * system screen-capture indicator remain visible until the user stops the session.
 * Only downscaled JPEG frames are sent to the configured private JARVIS Core vision endpoint.
 */
class ScreenShareService : Service() {
    private var projection: MediaProjection? = null
    private var virtualDisplay: VirtualDisplay? = null
    private var imageReader: ImageReader? = null
    private var captureThread: HandlerThread? = null
    private var captureHandler: Handler? = null
    private val uploader = Executors.newSingleThreadExecutor()
    private val stopping = AtomicBoolean(false)
    private val uploadingFrame = AtomicBoolean(false)
    @Volatile private var lastUploadElapsed = 0L
    private lateinit var secrets: SecretStore
    private var deviceId: String = ""

    private val projectionCallback = object : MediaProjection.Callback() {
        override fun onStop() {
            stopCapture(fromProjection = true)
        }
    }

    override fun onCreate() {
        super.onCreate()
        secrets = SecretStore(this)
        deviceId = getSharedPreferences(PREFS_DEVICE, MODE_PRIVATE).getString(KEY_DEVICE_ID, null)
            ?: UUID.randomUUID().toString().also {
                getSharedPreferences(PREFS_DEVICE, MODE_PRIVATE).edit().putString(KEY_DEVICE_ID, it).apply()
            }
        createNotificationChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) {
            stopCapture(fromProjection = false)
            return START_NOT_STICKY
        }
        if (projection != null) return START_NOT_STICKY

        val resultCode = intent?.getIntExtra(EXTRA_RESULT_CODE, 0) ?: 0
        val permissionData = if (Build.VERSION.SDK_INT >= 33) {
            intent?.getParcelableExtra(EXTRA_RESULT_DATA, Intent::class.java)
        } else {
            @Suppress("DEPRECATION")
            intent?.getParcelableExtra(EXTRA_RESULT_DATA) as? Intent
        }
        if (resultCode != RESULT_OK_COMPAT || permissionData == null) {
            stopSelf()
            return START_NOT_STICKY
        }

        try {
            startAsForeground()
            val manager = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
            val activeProjection = manager.getMediaProjection(resultCode, permissionData)
            projection = activeProjection
            activeProjection.registerCallback(projectionCallback, Handler(mainLooper))
            startCapture(activeProjection)
            getSharedPreferences(PREFS_SCREEN, MODE_PRIVATE).edit()
                .putBoolean(KEY_ACTIVE, true)
                .putString(KEY_LAST_ERROR, "")
                .apply()
        } catch (error: Exception) {
            getSharedPreferences(PREFS_SCREEN, MODE_PRIVATE).edit()
                .putBoolean(KEY_ACTIVE, false)
                .putString(KEY_LAST_ERROR, error.message ?: error.javaClass.simpleName)
                .apply()
            stopCapture(fromProjection = false)
        }
        return START_NOT_STICKY
    }

    private fun startAsForeground() {
        val stopIntent = Intent(this, ScreenShareService::class.java).setAction(ACTION_STOP)
        val pendingFlags = PendingIntent.FLAG_UPDATE_CURRENT or
            (if (Build.VERSION.SDK_INT >= 23) PendingIntent.FLAG_IMMUTABLE else 0)
        val stopPending = PendingIntent.getService(this, 1501, stopIntent, pendingFlags)
        val notificationBuilder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        val notification = notificationBuilder
            .setSmallIcon(android.R.drawable.presence_video_online)
            .setContentTitle("JARVIS GENESIS • Tela compartilhada")
            .setContentText("Quadros recentes são enviados ao núcleo visual. Toque em Parar para encerrar.")
            .setOngoing(true)
            .setCategory(Notification.CATEGORY_SERVICE)
            .addAction(Notification.Action.Builder(android.R.drawable.ic_media_pause, "Parar", stopPending).build())
            .build()
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    private fun startCapture(activeProjection: MediaProjection) {
        val metrics = resources.displayMetrics
        val screenWidth = metrics.widthPixels.coerceAtLeast(320)
        val screenHeight = metrics.heightPixels.coerceAtLeast(320)
        val density = metrics.densityDpi
        val reader = ImageReader.newInstance(screenWidth, screenHeight, PixelFormat.RGBA_8888, 2)
        imageReader = reader
        captureThread = HandlerThread("JarvisScreenCapture").also { it.start() }
        captureHandler = Handler(captureThread!!.looper)
        reader.setOnImageAvailableListener({ source ->
            val now = SystemClock.elapsedRealtime()
            if (now - lastUploadElapsed < FRAME_INTERVAL_MS || stopping.get()) return@setOnImageAvailableListener
            val image = runCatching { source.acquireLatestImage() }.getOrNull() ?: return@setOnImageAvailableListener
            lastUploadElapsed = now
            encodeAndUpload(image)
        }, captureHandler)
        virtualDisplay = activeProjection.createVirtualDisplay(
            "JARVIS GENESIS screen share",
            screenWidth,
            screenHeight,
            density,
            DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
            reader.surface,
            null,
            captureHandler
        ) ?: throw IllegalStateException("O Android não conseguiu iniciar a captura da tela.")
    }

    private fun encodeAndUpload(image: Image) {
        val jpeg = try {
            val bitmap = imageToBitmap(image) ?: return
            val scale = minOf(1.0, MAX_FRAME_WIDTH.toDouble() / bitmap.width.toDouble())
            val resized = if (scale < 1.0) {
                Bitmap.createScaledBitmap(
                    bitmap,
                    (bitmap.width * scale).toInt().coerceAtLeast(1),
                    (bitmap.height * scale).toInt().coerceAtLeast(1),
                    true
                )
            } else bitmap
            ByteArrayOutputStream().use { output ->
                resized.compress(Bitmap.CompressFormat.JPEG, JPEG_QUALITY, output)
                output.toByteArray()
            }.also {
                if (resized !== bitmap) resized.recycle()
                bitmap.recycle()
            }
        } catch (_: Exception) {
            null
        } finally {
            runCatching { image.close() }
        } ?: return

        val token = secrets.get("device_token").orEmpty()
        if (token.isBlank() || stopping.get()) return
        // Keep at most one upload in flight. A slow mobile connection must drop stale frames,
        // not build an unbounded queue of screenshots in memory.
        if (!uploadingFrame.compareAndSet(false, true)) return
        val encoded = Base64.encodeToString(jpeg, Base64.NO_WRAP)
        try {
            uploader.execute {
                try {
                    runCatching {
                        CoreApiClient(BuildConfig.JARVIS_CORE_URL, token, deviceId).uploadScreenFrame(encoded)
                    }.onSuccess {
                        getSharedPreferences(PREFS_SCREEN, MODE_PRIVATE).edit()
                            .putLong(KEY_LAST_FRAME_MS, System.currentTimeMillis())
                            .putString(KEY_LAST_ERROR, "")
                            .apply()
                    }.onFailure { error ->
                        getSharedPreferences(PREFS_SCREEN, MODE_PRIVATE).edit()
                            .putString(KEY_LAST_ERROR, error.message ?: "Falha ao enviar quadro")
                            .apply()
                    }
                } finally {
                    uploadingFrame.set(false)
                }
            }
        } catch (_: RejectedExecutionException) {
            uploadingFrame.set(false)
        }
    }

    private fun imageToBitmap(image: Image): Bitmap? {
        val plane = image.planes.firstOrNull() ?: return null
        val buffer: ByteBuffer = plane.buffer.duplicate().apply { rewind() }
        val pixelStride = plane.pixelStride
        val rowStride = plane.rowStride
        if (pixelStride < 4 || rowStride < image.width * pixelStride) return null

        // ImageReader rows may include padding, and the final row's buffer can be shorter than
        // rowStride * height. Read each RGBA pixel using its actual stride instead of assuming
        // the buffer is a tightly packed Bitmap.
        val pixels = IntArray(image.width * image.height)
        val limit = buffer.limit()
        for (y in 0 until image.height) {
            val rowStart = y * rowStride
            for (x in 0 until image.width) {
                val offset = rowStart + x * pixelStride
                if (offset < 0 || offset + 3 >= limit) return null
                val red = buffer.get(offset).toInt() and 0xFF
                val green = buffer.get(offset + 1).toInt() and 0xFF
                val blue = buffer.get(offset + 2).toInt() and 0xFF
                val alpha = buffer.get(offset + 3).toInt() and 0xFF
                pixels[y * image.width + x] = (alpha shl 24) or (red shl 16) or (green shl 8) or blue
            }
        }
        return Bitmap.createBitmap(image.width, image.height, Bitmap.Config.ARGB_8888).also {
            it.setPixels(pixels, 0, image.width, 0, 0, image.width, image.height)
        }
    }

    private fun stopCapture(fromProjection: Boolean) {
        if (!stopping.compareAndSet(false, true)) return
        captureHandler?.removeCallbacksAndMessages(null)
        runCatching { virtualDisplay?.release() }
        virtualDisplay = null
        runCatching { imageReader?.setOnImageAvailableListener(null, null) }
        runCatching { imageReader?.close() }
        imageReader = null
        captureThread?.quitSafely()
        captureThread = null
        captureHandler = null
        projection?.let { active ->
            runCatching { active.unregisterCallback(projectionCallback) }
            if (!fromProjection) runCatching { active.stop() }
        }
        projection = null
        getSharedPreferences(PREFS_SCREEN, MODE_PRIVATE).edit().putBoolean(KEY_ACTIVE, false).apply()
        val token = secrets.get("device_token").orEmpty()
        if (token.isNotBlank()) {
            runCatching {
                uploader.execute {
                    runCatching { CoreApiClient(BuildConfig.JARVIS_CORE_URL, token, deviceId).stopScreenShare() }
                    uploader.shutdown()
                }
            }
        } else uploader.shutdown()
        stopForeground(true)
        stopSelf()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Compartilhamento de tela JARVIS",
                NotificationManager.IMPORTANCE_LOW
            ).apply { description = "Notificação permanente enquanto a tela é compartilhada pelo usuário." }
            (getSystemService(NOTIFICATION_SERVICE) as NotificationManager).createNotificationChannel(channel)
        }
    }

    override fun onDestroy() {
        if (!stopping.get()) stopCapture(fromProjection = false)
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    companion object {
        const val ACTION_STOP = "com.jarvis.genesis.action.STOP_SCREEN_SHARE"
        const val EXTRA_RESULT_CODE = "projection_result_code"
        const val EXTRA_RESULT_DATA = "projection_result_data"
        const val PREFS_SCREEN = "jarvis_screen_share"
        const val KEY_ACTIVE = "active"
        const val KEY_LAST_FRAME_MS = "last_frame_ms"
        const val KEY_LAST_ERROR = "last_error"
        const val PREFS_DEVICE = "jarvis_device"
        const val KEY_DEVICE_ID = "id"
        private const val CHANNEL_ID = "jarvis_screen_share"
        private const val NOTIFICATION_ID = 1502
        private const val FRAME_INTERVAL_MS = 3_500L
        private const val MAX_FRAME_WIDTH = 640
        private const val JPEG_QUALITY = 45
        private const val RESULT_OK_COMPAT = -1
    }
}
