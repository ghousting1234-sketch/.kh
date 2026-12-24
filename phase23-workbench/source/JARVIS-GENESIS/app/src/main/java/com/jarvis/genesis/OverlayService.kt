package com.jarvis.genesis

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.ContentValues
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.MediaStore
import android.provider.Settings
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.content.Context
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.io.ByteArrayOutputStream
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID
import java.util.concurrent.Executors
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/** User-started mini chatbot overlay. It only talks to the JARVIS API and local chat log. */
class OverlayService : Service() {
    private lateinit var windowManager: WindowManager
    private lateinit var chatLog: ChatLogStore
    private lateinit var secrets: SecretStore
    private val worker = Executors.newSingleThreadExecutor()
    private val mainHandler = Handler(Looper.getMainLooper())
    private var overlay: View? = null
    private var transcript: LinearLayout? = null
    private var messageInput: EditText? = null
    private var sendButton: TextView? = null
    private var statusView: TextView? = null
    private val navy = Color.rgb(5, 14, 26)
    private val panel = Color.rgb(11, 25, 43)
    private val inner = Color.rgb(7, 18, 32)
    private val cyan = Color.rgb(75, 218, 242)
    private val white = Color.rgb(225, 238, 250)
    private val muted = Color.rgb(139, 162, 186)
    private val violet = Color.rgb(180, 151, 255)

    override fun onCreate() {
        super.onCreate()
        createChannel()
        startForeground(NOTIFICATION_ID, buildNotification())
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && !Settings.canDrawOverlays(this)) {
            stopSelf()
            return
        }
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        chatLog = ChatLogStore(this)
        secrets = SecretStore(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && !Settings.canDrawOverlays(this)) {
            stopSelf()
            return START_NOT_STICKY
        }
        if (::windowManager.isInitialized) showChatPanel()
        return START_STICKY
    }

    /** The minimize action opens the compact chat panel immediately, not MainActivity. */
    private fun showChatPanel() {
        removeOverlay()
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), dp(10), dp(12), dp(10))
            background = rounded(navy, 16, 0xFF2C6B87.toInt())
        }

        val header = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL; orientation = LinearLayout.HORIZONTAL }
        header.addView(ImageView(this).apply {
            setImageResource(R.drawable.reactor_core)
            scaleType = ImageView.ScaleType.CENTER_CROP
            background = rounded(panel, 7, 0xFF2C7896.toInt())
            clipToOutline = true
            contentDescription = "JARVIS GENESIS"
        }, LinearLayout.LayoutParams(dp(36), dp(36)).apply { rightMargin = dp(8) })
        val branding = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        branding.addView(TextView(this).apply {
            text = "JARVIS GENESIS"; textSize = 14f; setTextColor(white)
            typeface = Typeface.create("sans-serif", Typeface.BOLD)
        })
        branding.addView(TextView(this).apply {
            text = "MINI CHAT  •  HISTÓRICO LOCAL"; textSize = 8f; setTextColor(muted)
        })
        header.addView(branding, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        header.addView(headerAction("ZIP") { exportLogsZip() }, LinearLayout.LayoutParams(dp(42), dp(34)).apply { leftMargin = dp(3) })
        header.addView(headerImageAction("−") { showBubble() }, LinearLayout.LayoutParams(dp(34), dp(34)).apply { leftMargin = dp(3) })
        header.addView(headerAction("×") { stopSelf() }, LinearLayout.LayoutParams(dp(34), dp(34)).apply { leftMargin = dp(3) })
        root.addView(header)

        statusView = TextView(this).apply {
            text = if (isScreenShareActive()) {
                "VISÃO ATIVA • perguntas incluem o quadro recente da tela compartilhada. Use a notificação JARVIS para parar."
            } else {
                "Conecte-se ao núcleo e converse aqui. Compartilhe a tela no Centro de Controle para análise visual. Use ‘planejar:’ para gerar um plano."
            }
            textSize = 9f; setTextColor(if (isScreenShareActive()) cyan else muted); setPadding(0, dp(7), 0, dp(7))
        }
        root.addView(statusView)

        val scroll = ScrollView(this).apply {
            isFillViewport = true
            background = rounded(inner, 9, 0xFF28435A.toInt())
        }
        transcript = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), dp(7), dp(10), dp(7))
        }
        scroll.addView(transcript, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.addView(scroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))

        val bottom = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(8), 0, 0)
        }
        messageInput = EditText(this).apply {
            hint = "Mensagem para o JARVIS..."
            setHintTextColor(muted); setTextColor(white); textSize = 13f
            maxLines = 3; setPadding(dp(10), dp(7), dp(10), dp(7))
            background = rounded(inner, 8, 0xFF29465E.toInt())
            setSingleLine(false)
        }
        bottom.addView(messageInput, LinearLayout.LayoutParams(0, dp(44), 1f))
        sendButton = headerAction("Enviar") { sendMessage() }
        bottom.addView(sendButton, LinearLayout.LayoutParams(dp(68), dp(44)).apply { leftMargin = dp(7) })
        root.addView(bottom)

        val width = (resources.displayMetrics.widthPixels / resources.displayMetrics.density).toInt()
            .minus(24).coerceIn(dp(280), dp(380))
        val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE
        }
        val layout = WindowManager.LayoutParams(
            width, dp(430), type,
            WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.END
            x = dp(10); y = dp(100)
            softInputMode = WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
        }
        overlay = root
        runCatching { windowManager.addView(root, layout) }
            .onFailure { overlay = null; stopSelf() }
        refreshHistory()
    }

    /** Collapsing the chat leaves a tappable bubble; tapping it returns to this chat. */
    private fun showBubble() {
        removeOverlay()
        val bubble = FrameLayout(this).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(0xFF0C2842.toInt())
                setStroke(dp(2), 0xFF4BDAF2.toInt())
            }
            clipToOutline = true
            contentDescription = "Abrir Mini Chat JARVIS GENESIS"
            isClickable = true
            isFocusable = true
            setOnClickListener { showChatPanel() }
            addView(ImageView(this@OverlayService).apply {
                setImageResource(R.drawable.reactor_core)
                scaleType = ImageView.ScaleType.CENTER_CROP
                alpha = 0.96f
            }, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            addView(TextView(this@OverlayService).apply {
                text = "J"
                textSize = 17f
                setTextColor(Color.WHITE)
                typeface = Typeface.DEFAULT_BOLD
                gravity = Gravity.CENTER
                background = rounded(0xA8071222.toInt(), 30, 0x554BDAF2.toInt())
                isClickable = false
            }, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        }
        val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE
        }
        val layout = WindowManager.LayoutParams(
            dp(58), dp(58), type,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        ).apply { gravity = Gravity.TOP or Gravity.START; x = dp(24); y = dp(180) }
        var startX = 0
        var startY = 0
        var touchX = 0f
        var touchY = 0f
        var moved = false
        bubble.setOnTouchListener { touched, event ->
            when (event.action) {
                MotionEvent.ACTION_DOWN -> {
                    startX = layout.x; startY = layout.y
                    touchX = event.rawX; touchY = event.rawY; moved = false
                    true
                }
                MotionEvent.ACTION_MOVE -> {
                    val dx = event.rawX - touchX
                    val dy = event.rawY - touchY
                    if (kotlin.math.abs(dx) > dp(8) || kotlin.math.abs(dy) > dp(8)) moved = true
                    if (moved) {
                        layout.x = (startX + dx).toInt().coerceAtLeast(0)
                        layout.y = (startY + dy).toInt().coerceAtLeast(0)
                        runCatching { windowManager.updateViewLayout(touched, layout) }
                    }
                    true
                }
                MotionEvent.ACTION_UP -> {
                    if (!moved) {
                        touched.performClick()
                    }
                    true
                }
                else -> true
            }
        }
        overlay = bubble
        runCatching { windowManager.addView(bubble, layout) }
            .onFailure { overlay = null; stopSelf() }
    }

    private fun sendMessage() {
        val text = messageInput?.text?.toString()?.trim().orEmpty()
        if (text.isBlank()) return
        messageInput?.setText("")
        sendButton?.isEnabled = false
        val includeScreen = isScreenShareActive() && !text.trimStart().startsWith("planejar:", ignoreCase = true)
        statusView?.text = if (includeScreen) {
            "ANALISANDO A TELA • enviando o quadro recente ao modelo visual..."
        } else {
            "Núcleo adaptativo: escolhendo perfil rápido ou aprofundado..."
        }
        val userId = deviceId()
        worker.execute {
            val result = runCatching {
                chatLog.add("user", text)
                val token = secrets.get("device_token").orEmpty()
                if (token.isBlank()) {
                    "Este dispositivo ainda não está vinculado. Abra a central do JARVIS e faça o pareamento em Ajustes."
                } else {
                    CoreApiClient(BuildConfig.JARVIS_CORE_URL, token, userId).respond(text, includeScreen = includeScreen)
                }
            }
            val answer = result.getOrElse { "Não consegui acessar o Núcleo JARVIS: ${it.message ?: it.javaClass.simpleName}" }
            runCatching { chatLog.add("assistant", answer) }
            mainHandler.post {
                sendButton?.isEnabled = true
                statusView?.text = when {
                    result.isFailure -> "Falha de conexão ou análise visual • tente novamente"
                    includeScreen -> "Análise visual concluída • resposta salva no histórico"
                    else -> "Núcleo consultado • histórico salvo"
                }
                refreshHistory()
            }
        }
    }

    private fun refreshHistory() {
        worker.execute {
            val messages = runCatching { chatLog.recent(60) }.getOrDefault(emptyList())
            mainHandler.post {
                val target = transcript ?: return@post
                target.removeAllViews()
                if (messages.isEmpty()) {
                    appendLine("JARVIS", "Mini Chat pronto. Envie sua primeira mensagem.", cyan)
                } else {
                    messages.forEach { item ->
                        appendLine(if (item.role == "user") "VOCÊ" else "JARVIS", item.body,
                            if (item.role == "user") violet else white)
                    }
                }
                (target.parent as? ScrollView)?.post { (target.parent as? ScrollView)?.fullScroll(View.FOCUS_DOWN) }
            }
        }
    }

    private fun appendLine(label: String, body: String, color: Int) {
        val target = transcript ?: return
        val group = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, dp(5), 0, dp(5))
        }
        group.addView(TextView(this).apply {
            text = label; textSize = 9f; setTextColor(color); typeface = Typeface.DEFAULT_BOLD
        })
        group.addView(TextView(this).apply {
            text = body; textSize = 12f; setTextColor(white); setPadding(0, dp(2), 0, 0)
        })
        target.addView(group, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
    }

    /** Explicit local export: encrypted local history is unzipped only on the user's tap. */
    private fun exportLogsZip() {
        statusView?.text = "Preparando ZIP do histórico..."
        worker.execute {
            val result = runCatching {
                val messages = chatLog.recent(500)
                val text = buildString {
                    append("JARVIS GENESIS — HISTÓRICO DE CONVERSAS\n")
                    append("Exportado em: ").append(Date()).append("\n\n")
                    messages.forEach { item ->
                        append(if (item.role == "user") "VOCÊ" else "JARVIS")
                        append(" [").append(item.createdAt).append("]\n")
                        append(item.body).append("\n\n")
                    }
                }
                val manifest = """{"format":"jarvis-chat-export-v1","messages":${messages.size},"created_at":"${Date()}"}"""
                val bytes = ByteArrayOutputStream().use { output ->
                    ZipOutputStream(output).use { zip ->
                        zip.putNextEntry(ZipEntry("chat-log.txt"))
                        zip.write(text.toByteArray(Charsets.UTF_8))
                        zip.closeEntry()
                        zip.putNextEntry(ZipEntry("manifest.json"))
                        zip.write(manifest.toByteArray(Charsets.UTF_8))
                        zip.closeEntry()
                    }
                    output.toByteArray()
                }
                val stamp = SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(Date())
                saveZip("jarvis-chat-$stamp.zip", bytes)
            }
            mainHandler.post {
                statusView?.text = result.fold(
                    { "ZIP salvo em Downloads/JARVIS • histórico exportado" },
                    { "Não foi possível criar o ZIP: ${it.message ?: "erro desconhecido"}" }
                )
                Toast.makeText(this, result.fold({ "ZIP do JARVIS salvo em Downloads/JARVIS" }, { "Falha ao exportar ZIP: ${it.message}" }), Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun saveZip(fileName: String, bytes: ByteArray): String {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val values = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, fileName)
                put(MediaStore.Downloads.MIME_TYPE, "application/zip")
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/JARVIS")
                put(MediaStore.Downloads.IS_PENDING, 1)
            }
            val uri = contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                ?: error("O Android não criou o arquivo de destino.")
            try {
                contentResolver.openOutputStream(uri, "w")?.use { it.write(bytes) }
                    ?: error("Não foi possível gravar o ZIP.")
                val ready = ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }
                contentResolver.update(uri, ready, null, null)
                return uri.toString()
            } catch (error: Exception) {
                contentResolver.delete(uri, null, null)
                throw error
            }
        }
        val folder = getExternalFilesDir(Environment.DIRECTORY_DOCUMENTS) ?: filesDir
        if (!folder.exists()) folder.mkdirs()
        val target = java.io.File(folder, fileName)
        target.writeBytes(bytes)
        return target.absolutePath
    }

    private fun headerImageAction(label: String, action: () -> Unit): FrameLayout = FrameLayout(this).apply {
        contentDescription = "Minimizar Mini Chat JARVIS GENESIS"
        isClickable = true
        isFocusable = true
        background = rounded(panel, 8, 0xFF1D4966.toInt())
        clipToOutline = true
        addView(ImageView(this@OverlayService).apply {
            setImageResource(R.drawable.reactor_core)
            scaleType = ImageView.ScaleType.CENTER_CROP
            alpha = 0.9f
        }, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        addView(TextView(this@OverlayService).apply {
            text = label
            textSize = 21f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            typeface = Typeface.DEFAULT_BOLD
            background = rounded(0xB8071222.toInt(), 8, 0x554BDAF2.toInt())
            isClickable = false
        }, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        setOnClickListener { action() }
    }

    private fun headerAction(label: String, action: () -> Unit): TextView = TextView(this).apply {
        text = label; textSize = if (label.length == 1) 20f else 10f
        gravity = Gravity.CENTER; setTextColor(cyan); typeface = Typeface.DEFAULT_BOLD
        background = rounded(panel, 8, 0xFF1D4966.toInt())
        isClickable = true; isFocusable = true
        setOnClickListener { action() }
    }

    private fun rounded(color: Int, radius: Int, stroke: Int) = GradientDrawable().apply {
        setColor(color); cornerRadius = dp(radius).toFloat(); setStroke(dp(1), stroke)
    }

    private fun removeOverlay() {
        val current = overlay
        if (current != null) {
            runCatching { windowManager.removeView(current) }
            overlay = null
        }
        val inputManager = getSystemService(Context.INPUT_METHOD_SERVICE) as InputMethodManager
        messageInput?.let { inputManager.hideSoftInputFromWindow(it.windowToken, 0) }
        transcript = null
        messageInput = null
        sendButton = null
        statusView = null
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun isScreenShareActive(): Boolean = getSharedPreferences(
        ScreenShareService.PREFS_SCREEN, MODE_PRIVATE
    ).getBoolean(ScreenShareService.KEY_ACTIVE, false)

    private fun deviceId(): String = getSharedPreferences("jarvis_device", MODE_PRIVATE).getString("id", null)
        ?: UUID.randomUUID().toString().also {
            getSharedPreferences("jarvis_device", MODE_PRIVATE).edit().putString("id", it).apply()
        }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(CHANNEL_ID, "JARVIS GENESIS Mini Chat", NotificationManager.IMPORTANCE_LOW)
            getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val open = PendingIntent.getActivity(
            this, 1, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID).setContentTitle("JARVIS Mini Chat está ativo")
                .setContentText("Toque na bolha para abrir o painel compacto.")
                .setSmallIcon(android.R.drawable.ic_dialog_info).setContentIntent(open).setOngoing(true).build()
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this).setContentTitle("JARVIS Mini Chat está ativo")
                .setContentText("Toque na bolha para abrir o painel compacto.")
                .setSmallIcon(android.R.drawable.ic_dialog_info).setContentIntent(open).setOngoing(true).build()
        }
    }

    override fun onDestroy() {
        removeOverlay()
        worker.shutdownNow()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    companion object {
        private const val CHANNEL_ID = "jarvis_overlay"
        private const val NOTIFICATION_ID = 2301
    }
}
