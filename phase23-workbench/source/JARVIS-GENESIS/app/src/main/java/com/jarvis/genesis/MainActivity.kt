package com.jarvis.genesis

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.Context
import android.media.projection.MediaProjectionManager
import android.net.Uri
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.RecognitionListener
import android.speech.tts.TextToSpeech
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.widget.Button
import android.widget.ArrayAdapter
import android.widget.Spinner
import android.text.InputType
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.util.Locale
import java.util.UUID
import java.util.concurrent.Executors

/** JARVIS GENESIS control center. Voice capture is user-initiated, never silently always-on. */
class MainActivity : Activity(), TextToSpeech.OnInitListener {
    private lateinit var log: ChatLogStore
    private lateinit var secrets: SecretStore
    private lateinit var fileForge: FileForgeStore
    private lateinit var transcript: LinearLayout
    private lateinit var input: EditText
    private lateinit var statusText: TextView
    private lateinit var sendButton: Button
    private var activeStreamCancellation: StreamCancellation? = null
    private lateinit var tabContent: LinearLayout
    private lateinit var tabScrollView: ScrollView
    private lateinit var scrollSlider: VerticalScrollSlider
    private lateinit var tabStrip: LinearLayout
    private lateinit var coreStatus: TextView
    private var turboRouterStatus: TextView? = null
    private var reactorView: ReactorView? = null
    private var reactorStatus: TextView? = null
    private var neuralReady: Boolean? = null
    private var visionReady = false
    private var visionSetupMessage = ""
    private var screenShareStatus: TextView? = null
    private var pendingScreenShareAfterNotification = false
    private var healthCheckGeneration = 0
    private var speechRecognizer: SpeechRecognizer? = null
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var listeningEnabled = true
    private var speakingEnabled = true
    private var currentTab = TAB_CORE
    private val worker = Executors.newSingleThreadExecutor()
    private val healthWorker = Executors.newSingleThreadExecutor()
    private val healthHandler = Handler(Looper.getMainLooper())
    private val healthRefresh = object : Runnable {
        override fun run() {
            if (::secrets.isInitialized && currentTab == TAB_SETTINGS && !isFinishing) updateCoreStatus()
            healthHandler.postDelayed(this, 15_000L)
        }
    }
    private val navy = Color.rgb(5, 14, 26)
    private val panel = Color.rgb(11, 25, 43)
    private val inner = Color.rgb(7, 18, 32)
    private val cyan = Color.rgb(75, 218, 242)
    private val white = Color.rgb(225, 238, 250)
    private val muted = Color.rgb(139, 162, 186)
    private val violet = Color.rgb(180, 151, 255)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = navy
        window.navigationBarColor = navy
        window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        log = ChatLogStore(this)
        secrets = SecretStore(this)
        fileForge = FileForgeStore(this)
        tts = TextToSpeech(this, this)
        buildUi()
        renderHistory()
    }

    private fun buildUi() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = getDrawable(R.drawable.jarvis_app_background)
            setPadding(dp(12), dp(10), dp(12), dp(10))
        }

        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(6), dp(2), dp(6), dp(10))
        }
        val mark = ImageView(this).apply {
            setImageResource(R.drawable.reactor_core)
            scaleType = ImageView.ScaleType.CENTER_CROP
            background = rounded(panel, 10, 0xFF2C7896.toInt())
            clipToOutline = true
            contentDescription = "Símbolo visual do JARVIS GENESIS"
        }
        header.addView(mark, LinearLayout.LayoutParams(dp(44), dp(44)).apply { rightMargin = dp(8) })
        val branding = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        branding.addView(TextView(this).apply {
            text = "JARVIS"; textSize = 22f; setTextColor(white)
            typeface = Typeface.create("sans-serif", Typeface.BOLD)
        })
        branding.addView(TextView(this).apply {
            text = "CENTRO DE CONTROLE"; textSize = 9f; setTextColor(muted)
            letterSpacing = 0.08f
        })
        header.addView(branding, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        statusText = TextView(this).apply {
            text = "●  Pronto. Toque no microfone."
            textSize = 11f; setTextColor(white); gravity = Gravity.CENTER
            setPadding(dp(12), dp(9), dp(12), dp(9)); background = rounded(panel, 3, 0xFF1A3652.toInt())
        }
        header.addView(statusText)
        val minimize = FrameLayout(this).apply {
            contentDescription = "Minimizar JARVIS para bolha flutuante"
            isClickable = true
            isFocusable = true
            background = rounded(panel, 8, 0xFF1A4965.toInt())
            clipToOutline = true
            setOnClickListener { enableOverlay() }
            addView(ImageView(this@MainActivity).apply {
                setImageResource(R.drawable.reactor_core)
                scaleType = ImageView.ScaleType.CENTER_CROP
                alpha = 0.92f
            }, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            addView(TextView(this@MainActivity).apply {
                text = "−"
                textSize = 23f
                setTextColor(white)
                gravity = Gravity.CENTER
                typeface = Typeface.DEFAULT_BOLD
                background = rounded(0xB8071222.toInt(), 8, 0x664BDAF2.toInt())
                isClickable = false
            }, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        }
        header.addView(minimize, LinearLayout.LayoutParams(dp(40), dp(40)).apply { leftMargin = dp(6) })
        root.addView(header)
        val line = View(this).apply { setBackgroundColor(0xFF1C4663.toInt()) }
        root.addView(line, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)))

        val content = LinearLayout(this).apply {
            orientation = if (resources.configuration.screenWidthDp >= 600) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
            setPadding(0, dp(12), 0, 0)
        }
        val left = createLeftPanel()
        val right = createConversationPanel()
        if (content.orientation == LinearLayout.HORIZONTAL) {
            content.addView(left, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 0.38f).apply { rightMargin = dp(8) })
            content.addView(right, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 0.62f))
        } else {
            content.addView(left, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 0.47f).apply { bottomMargin = dp(8) })
            content.addView(right, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 0.53f))
        }
        root.addView(content, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        setContentView(root)
    }

    private fun createLeftPanel(): View {
        val frame = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), dp(8), dp(10), dp(8))
            background = rounded(panel, 2, 0xFF29465E.toInt())
        }
        tabStrip = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        frame.addView(tabStrip)
        refreshTabs()
        tabContent = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), dp(10), dp(10), dp(8))
            background = rounded(inner, 2, 0xFF7D8B98.toInt())
        }
        val contentViewport = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.TOP
        }
        tabScrollView = ScrollView(this).apply {
            isFillViewport = true
            isVerticalScrollBarEnabled = false
            overScrollMode = View.OVER_SCROLL_NEVER
            addView(tabContent, FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ))
            setOnScrollChangeListener { _, scrollY, _, _, _ ->
                if (::scrollSlider.isInitialized) scrollSlider.updateScroll(
                    scrollY, tabContent.height, height
                )
            }
        }
        scrollSlider = VerticalScrollSlider(this)
        contentViewport.addView(tabScrollView, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f))
        contentViewport.addView(scrollSlider, LinearLayout.LayoutParams(dp(28), ViewGroup.LayoutParams.MATCH_PARENT).apply {
            leftMargin = dp(5)
            rightMargin = dp(1)
        })
        frame.addView(contentViewport, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        renderLeftTab()
        tabScrollView.post { updateScrollSlider() }
        return frame
    }

    private fun refreshTabs() {
        if (!::tabStrip.isInitialized) return
        tabStrip.removeAllViews()
        tabStrip.addView(tabButton("Núcleo", TAB_CORE), LinearLayout.LayoutParams(dp(68), dp(34)))
        tabStrip.addView(tabButton("Ajustes", TAB_SETTINGS), LinearLayout.LayoutParams(dp(74), dp(34)))
        tabStrip.addView(tabButton("Arquivos", TAB_FILES), LinearLayout.LayoutParams(dp(76), dp(34)))
    }

    private fun tabButton(label: String, tab: Int) = Button(this).apply {
        text = label; textSize = 11f; isAllCaps = false
        setOnClickListener { currentTab = tab; refreshTabs(); renderLeftTab() }
        background = rounded(if (currentTab == tab) 0xFF12334A.toInt() else panel, 2, 0xFF334E64.toInt())
        setTextColor(if (currentTab == tab) cyan else muted)
    }

    private fun renderLeftTab() {
        if (!::tabContent.isInitialized) return
        tabContent.removeAllViews()
        if (::tabScrollView.isInitialized) tabScrollView.scrollTo(0, 0)
        if (currentTab == TAB_CORE) {
            tabContent.addView(TextView(this).apply {
                text = "Núcleo de voz"; textSize = 17f; setTextColor(white); typeface = Typeface.DEFAULT_BOLD
            })
            tabContent.addView(TextView(this).apply {
                text = "Projeção em tempo real"; textSize = 10f; setTextColor(muted)
            })
            tabContent.addView(TextView(this).apply {
                text = "NÚCLEO  /  01"; textSize = 9f; setTextColor(muted); setPadding(0, dp(12), 0, dp(3))
                letterSpacing = 0.1f
            })
            val reactor = ReactorView(this).apply {
                contentDescription = "Reator holográfico animado do núcleo JARVIS"
                setEngineReady(neuralReady == true)
            }
            reactorView = reactor
            tabContent.addView(reactor, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(138)))
            val reactorLabel = TextView(this).apply {
                text = when (neuralReady) {
                    true -> "NÚCLEO NEURAL • PRONTO"
                    false -> "NÚCLEO NEURAL • AGUARDANDO MODELO"
                    null -> "NÚCLEO NEURAL • VERIFICANDO CONEXÃO"
                }
                textSize = 9f; setTextColor(if (neuralReady == true) cyan else muted)
                gravity = Gravity.CENTER; setPadding(0, dp(3), 0, dp(6)); letterSpacing = 0.08f
            }
            reactorStatus = reactorLabel
            tabContent.addView(reactorLabel)
            tabContent.addView(TextView(this).apply {
                text = "SINAL DO MICROFONE"; textSize = 9f; setTextColor(muted); setPadding(0, dp(2), 0, dp(6))
                letterSpacing = 0.06f
            })
            val signal = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
            val heights = intArrayOf(5,8,12,8,15,10,18,12,20,13,16,8,14,10,18,9,12,6)
            heights.forEach { h ->
                signal.addView(View(this).apply { setBackgroundColor(cyan) }, LinearLayout.LayoutParams(dp(2), dp(h)).apply { marginEnd = dp(5) })
            }
            signal.setOnClickListener { if (listeningEnabled) startVoiceCapture() else showMessage("Ative o microfone primeiro.") }
            tabContent.addView(signal, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(24)))
            val mic = actionButton(if (listeningEnabled) "Pausar microfone" else "Ativar microfone", ::toggleListening)
            tabContent.addView(mic, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(40)).apply { topMargin = dp(6) })

            val sharing = isScreenShareActive()
            screenShareStatus = TextView(this).apply {
                text = screenShareLabel()
                textSize = 9f
                setTextColor(if (sharing) cyan else muted)
                gravity = Gravity.CENTER
                setPadding(0, dp(7), 0, dp(4))
            }
            tabContent.addView(screenShareStatus)
            tabContent.addView(actionButton(
                if (sharing) "ENCERRAR COMPARTILHAMENTO" else "COMPARTILHAR TELA COM JARVIS",
                { if (isScreenShareActive()) stopScreenShare() else requestScreenShare() }
            ), LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(40)).apply { topMargin = dp(2) })
            tabContent.addView(TextView(this).apply {
                text = "O Android exibirá o aviso de captura e a notificação permanente. Quadros reduzidos são enviados ao modelo visual privado; nada é gravado no histórico de imagens. Não compartilhe telas com senhas ou dados privados."
                textSize = 8f
                setTextColor(muted)
                setPadding(0, dp(5), 0, 0)
            })
        } else if (currentTab == TAB_SETTINGS) {
            tabContent.addView(TextView(this).apply {
                text = "Ajustes do sistema"; textSize = 17f; setTextColor(white); typeface = Typeface.DEFAULT_BOLD
            })
            tabContent.addView(TextView(this).apply {
                text = "NÚCLEO JARVIS • PROVEDOR PRÓPRIO"; textSize = 9f; setTextColor(cyan); setPadding(0, dp(4), 0, dp(14))
            })
            coreStatus = TextView(this).apply { textSize = 12f; setTextColor(white); setPadding(dp(10), dp(10), dp(10), dp(10)); background = rounded(panel, 8, 0xFF23445F.toInt()) }
            tabContent.addView(coreStatus, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
            updateCoreStatus()
            tabContent.addView(createDevicePairingCard(), LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { bottomMargin = dp(10) })
            tabContent.addView(TextView(this).apply {
                text = "O JARVIS mantém o motor local como fallback. Você também pode conectar o TurboRouter: a chave será enviada por HTTPS e armazenada criptografada no servidor, sem ficar salva no APK ou no celular."
                textSize = 10f; setTextColor(muted); setPadding(0, dp(10), 0, dp(10))
            })
            tabContent.addView(TextView(this).apply {
                text = "TURBOROUTER • PROVEDOR ONLINE"; textSize = 10f; setTextColor(cyan); setPadding(0, dp(8), 0, dp(5))
            })
            turboRouterStatus = TextView(this).apply {
                text = "Status TurboRouter: verificando..."; textSize = 10f; setTextColor(white)
                setPadding(dp(10), dp(9), dp(10), dp(9)); background = rounded(panel, 8, 0xFF23445F.toInt())
            }
            tabContent.addView(turboRouterStatus, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
            val turboKey = EditText(this).apply {
                hint = "API Key TurboRouter (sk...)"
                setHintTextColor(muted); setTextColor(white); textSize = 12f; setSingleLine(true)
                inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
                background = rounded(panel, 8, 0xFF23445F.toInt()); setPadding(dp(10), dp(8), dp(10), dp(8))
            }
            tabContent.addView(turboKey, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(44)).apply { topMargin = dp(8) })
            val turboModel = Spinner(this).apply {
                adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_item, listOf("FABLE", "OPUS")).also {
                    it.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
                }
            }
            tabContent.addView(turboModel, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(44)).apply { topMargin = dp(5) })
            tabContent.addView(actionButton("CONECTAR API KEY TURBOROUTER", {
                val key = turboKey.text.toString().trim()
                val family = if (turboModel.selectedItemPosition == 1) "opus" else "fable"
                turboKey.setText("")
                connectTurboRouter(key, family)
            }), LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(40)).apply { topMargin = dp(6) })
            tabContent.addView(actionButton("ALTERNAR FABLE / OPUS", {
                val family = if (turboModel.selectedItemPosition == 1) "opus" else "fable"
                switchTurboRouterModel(family)
            }), LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(40)).apply { topMargin = dp(6) })
            tabContent.addView(actionButton("USAR MOTOR LOCAL (OLLAMA)", ::disconnectTurboRouter),
                LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(40)).apply { topMargin = dp(6) })
            tabContent.addView(TextView(this).apply {
                text = "A validação consulta somente o catálogo de modelos. A geração online só acontece quando você conversa com o JARVIS. Consulte os limites e possíveis cobranças da sua conta TurboRouter."
                textSize = 9f; setTextColor(muted); setPadding(0, dp(6), 0, dp(8))
            })
            refreshTurboRouterStatus()
            tabContent.addView(actionButton("ATUALIZAR STATUS DO NÚCLEO", ::updateCoreStatus),
                LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(40)).apply { topMargin = dp(6) })
            tabContent.addView(actionButton("HISTÓRICO DE CONVERSAS", ::showHistory),
                LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(40)).apply { topMargin = dp(6) })
            val spacer = View(this)
            tabContent.addView(spacer, LinearLayout.LayoutParams(1, 0, 1f))
            tabContent.addView(TextView(this).apply {
                text = "Conectores: Android disponível • GitHub/Railway aguardam autorização • Memória local protegida"
                textSize = 9f; setTextColor(muted)
            })
        } else {
            renderFileForgeTab()
        }
        if (::tabScrollView.isInitialized) tabScrollView.post { updateScrollSlider() }
    }

    private fun createDevicePairingCard(): View {
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), dp(10), dp(10), dp(10))
            background = rounded(panel, 8, 0xFF2C7896.toInt())
        }
        card.addView(TextView(this).apply {
            text = "VINCULAR DISPOSITIVO ANDROID"
            textSize = 11f
            setTextColor(cyan)
            typeface = Typeface.DEFAULT_BOLD
            letterSpacing = 0.06f
        })
        card.addView(TextView(this).apply {
            text = "Gere um código de uso único no Centro de Controle > Segurança e informe-o aqui para autorizar este celular."
            textSize = 9f
            setTextColor(muted)
            setPadding(0, dp(5), 0, dp(7))
        })
        val pairCode = EditText(this).apply {
            hint = "Código único de pareamento do JARVIS"
            setHintTextColor(muted)
            setTextColor(white)
            textSize = 12f
            setSingleLine(true)
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            background = rounded(inner, 8, 0xFF23445F.toInt())
            setPadding(dp(10), dp(8), dp(10), dp(8))
        }
        card.addView(pairCode, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(44)
        ))
        card.addView(actionButton("VINCULAR DISPOSITIVO", {
            val code = pairCode.text.toString().trim()
            pairDevice(code)
        }), LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(40)
        ).apply { topMargin = dp(7) })
        return card
    }

    private fun updateScrollSlider() {
        if (!::tabScrollView.isInitialized || !::scrollSlider.isInitialized || !::tabContent.isInitialized) return
        scrollSlider.updateScroll(tabScrollView.scrollY, tabContent.height, tabScrollView.height)
    }

    /** A visible vertical slider synchronized with the tab's scroll position. */
    private inner class VerticalScrollSlider(context: Context) : View(context) {
        private val trackPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = 0xFF29465E.toInt()
            style = Paint.Style.FILL
        }
        private val thumbPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = cyan
            style = Paint.Style.FILL
        }
        private var currentScroll = 0
        private var contentSize = 0
        private var viewportSize = 0
        private var scrollRange = 0
        private var dragging = false

        init {
            isClickable = true
            isFocusable = true
            contentDescription = "Slider vertical para navegar pelos controles e opções desta aba"
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
        }

        fun updateScroll(scrollY: Int, contentHeight: Int, visibleHeight: Int) {
            currentScroll = scrollY.coerceAtLeast(0)
            contentSize = contentHeight.coerceAtLeast(0)
            viewportSize = visibleHeight.coerceAtLeast(0)
            scrollRange = (contentSize - viewportSize).coerceAtLeast(0)
            alpha = if (scrollRange > 0) 1f else 0.55f
            invalidate()
        }

        private fun trackTop(): Float = dp(8).toFloat()
        private fun trackBottom(): Float = (height - dp(8)).coerceAtLeast(dp(16)).toFloat()
        private fun thumbHeight(): Float {
            val trackHeight = (trackBottom() - trackTop()).coerceAtLeast(1f)
            if (contentSize <= 0 || viewportSize <= 0) return dp(28).toFloat()
            val minimumThumb = minOf(dp(28).toFloat(), trackHeight)
            return (trackHeight * viewportSize / contentSize.toFloat())
                .coerceIn(minimumThumb, trackHeight)
        }

        override fun onDraw(canvas: Canvas) {
            super.onDraw(canvas)
            val centerX = width / 2f
            val top = trackTop()
            val bottom = trackBottom()
            val track = RectF(centerX - dp(2), top, centerX + dp(2), bottom)
            canvas.drawRoundRect(track, dp(3).toFloat(), dp(3).toFloat(), trackPaint)
            val thumb = thumbHeight()
            val available = (bottom - top - thumb).coerceAtLeast(0f)
            val fraction = if (scrollRange > 0) currentScroll.toFloat() / scrollRange else 0f
            val thumbTop = top + available * fraction.coerceIn(0f, 1f)
            val thumbRect = RectF(centerX - dp(6), thumbTop, centerX + dp(6), thumbTop + thumb)
            canvas.drawRoundRect(thumbRect, dp(6).toFloat(), dp(6).toFloat(), thumbPaint)
        }

        override fun onTouchEvent(event: MotionEvent): Boolean {
            if (scrollRange <= 0) return false
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN, MotionEvent.ACTION_MOVE -> {
                    dragging = true
                    parent?.requestDisallowInterceptTouchEvent(true)
                    val top = trackTop()
                    val bottom = trackBottom()
                    val thumb = thumbHeight()
                    val available = (bottom - top - thumb).coerceAtLeast(1f)
                    val fraction = ((event.y - top - thumb / 2f) / available).coerceIn(0f, 1f)
                    tabScrollView.scrollTo(0, (scrollRange * fraction).toInt())
                    return true
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    dragging = false
                    parent?.requestDisallowInterceptTouchEvent(false)
                    performClick()
                    return true
                }
            }
            return dragging
        }

        override fun performClick(): Boolean {
            super.performClick()
            return true
        }
    }

    private fun renderFileForgeTab() {
        tabContent.addView(TextView(this).apply {
            text = "FILE FORGE"; textSize = 17f; setTextColor(white); typeface = Typeface.DEFAULT_BOLD
        })
        tabContent.addView(TextView(this).apply {
            text = "ARQUIVOS LOCAIS • ESPAÇO PRIVADO"; textSize = 9f; setTextColor(cyan); setPadding(0, dp(3), 0, dp(8))
        })
        tabContent.addView(actionButton("IMPORTAR ARQUIVOS", ::chooseFiles),
            LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(38)))
        tabContent.addView(actionButton("CRIAR ZIP DOS ARQUIVOS", ::chooseZipDestination),
            LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(38)).apply { topMargin = dp(5) })
        val records = fileForge.list()
        tabContent.addView(TextView(this).apply {
            text = "${records.size}/20 arquivos • até 2 MB por arquivo"; textSize = 10f; setTextColor(muted); setPadding(0, dp(8), 0, dp(5))
        })
        val list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        if (records.isEmpty()) {
            list.addView(TextView(this).apply {
                text = "Nenhum arquivo importado. Toque em IMPORTAR ARQUIVOS e escolha documentos no seletor do Android."
                textSize = 11f; setTextColor(muted); setPadding(dp(5), dp(10), dp(5), dp(10))
            })
        } else {
            records.forEach { record ->
                val row = LinearLayout(this).apply {
                    orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
                    setPadding(dp(4), dp(5), dp(4), dp(5))
                }
                val details = TextView(this).apply {
                    text = "${record.name}\n${formatBytes(record.sizeBytes)}"; textSize = 10f; setTextColor(white)
                }
                row.addView(details, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
                row.addView(actionButton("REMOVER", {
                    AlertDialog.Builder(this@MainActivity)
                        .setMessage("Remover ${record.name} do espaço privado do JARVIS?")
                        .setPositiveButton("REMOVER") { _, _ ->
                            runCatching { fileForge.remove(record.id) }
                                .onFailure { showMessage("Não foi possível remover: ${it.message}") }
                            renderLeftTab()
                        }
                        .setNegativeButton("CANCELAR", null).show()
                }), LinearLayout.LayoutParams(dp(70), dp(32)))
                list.addView(row, LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
                ))
                val separator = View(this).apply { setBackgroundColor(0xFF29465E.toInt()) }
                list.addView(separator, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)))
            }
        }
        tabContent.addView(list, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
        ))
        tabContent.addView(TextView(this).apply {
            text = "Importação apenas de arquivos escolhidos por você. Cópias ficam criptografadas no armazenamento privado do app; nenhum acesso geral ao telefone é solicitado."
            textSize = 8f; setTextColor(muted); setPadding(0, dp(5), 0, 0)
        })
    }

    private fun formatBytes(bytes: Long): String = when {
        bytes >= 1024L * 1024L -> String.format(Locale.US, "%.2f MB", bytes / (1024.0 * 1024.0))
        bytes >= 1024L -> String.format(Locale.US, "%.1f KB", bytes / 1024.0)
        else -> "$bytes B"
    }

    private fun chooseFiles() {
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
            putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        }
        runCatching { startActivityForResult(intent, REQUEST_FILE_IMPORT) }
            .onFailure { showMessage("O seletor de arquivos não pôde ser aberto: ${it.message}") }
    }

    private fun chooseZipDestination() {
        if (fileForge.list().isEmpty()) { showMessage("Importe pelo menos um arquivo antes de criar o ZIP."); return }
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "application/zip"
            putExtra(Intent.EXTRA_TITLE, "jarvis-file-forge.zip")
        }
        runCatching { startActivityForResult(intent, REQUEST_FILE_EXPORT) }
            .onFailure { showMessage("O seletor de destino não pôde ser aberto: ${it.message}") }
    }

    private fun importChosenFiles(uris: List<Uri>) {
        if (uris.isEmpty()) return
        setStatus("●  Importando arquivos selecionados...")
        worker.execute {
            val result = runCatching { fileForge.importSelected(contentResolver, uris) }
            runOnUiThread {
                result.onSuccess { imported ->
                    renderLeftTab()
                    val skipped = if (imported.skipped.isEmpty()) "" else "\n\nIgnorados:\n${imported.skipped.joinToString("\n")}"
                    showMessage("${imported.imported.size} arquivo(s) importado(s).${skipped}")
                    setStatus("●  File Forge atualizado")
                }.onFailure { error ->
                    showMessage("Falha ao importar: ${error.message}")
                    setStatus("●  Importação não concluída")
                }
            }
        }
    }

    private fun exportChosenZip(uri: Uri) {
        setStatus("●  Criando ZIP do File Forge...")
        worker.execute {
            val result = runCatching { fileForge.writeZip(contentResolver, uri) }
            runOnUiThread {
                result.onSuccess { count ->
                    showMessage("ZIP criado com $count arquivo(s) e manifest.json no destino escolhido.")
                    setStatus("●  Exportação concluída")
                }.onFailure { error ->
                    showMessage("Não foi possível criar o ZIP: ${error.message}")
                    setStatus("●  Exportação não concluída")
                }
            }
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQUEST_SCREEN_CAPTURE) {
            if (resultCode == RESULT_OK && data != null) {
                val serviceIntent = Intent(this, ScreenShareService::class.java).apply {
                    putExtra(ScreenShareService.EXTRA_RESULT_CODE, resultCode)
                    putExtra(ScreenShareService.EXTRA_RESULT_DATA, data)
                }
                try {
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(serviceIntent) else startService(serviceIntent)
                    setStatus("●  Compartilhamento de tela solicitado ao Android")
                } catch (error: Exception) {
                    showMessage("Não foi possível iniciar o compartilhamento: ${error.message}")
                }
                Handler(Looper.getMainLooper()).postDelayed({ if (currentTab == TAB_CORE) renderLeftTab() }, 500L)
            } else {
                showMessage("O compartilhamento foi cancelado. Nenhuma captura foi iniciada.")
            }
            return
        }
        if (resultCode != RESULT_OK || data == null) return
        when (requestCode) {
            REQUEST_FILE_IMPORT -> {
                val selected = mutableListOf<Uri>()
                data.clipData?.let { clip ->
                    for (index in 0 until clip.itemCount) clip.getItemAt(index).uri?.let(selected::add)
                }
                if (selected.isEmpty()) data.data?.let(selected::add)
                importChosenFiles(selected)
            }
            REQUEST_FILE_EXPORT -> data.data?.let(::exportChosenZip)
        }
    }

    private fun createConversationPanel(): View {
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), dp(10), dp(12), dp(10))
            background = rounded(panel, 2, 0xFF233B51.toInt())
        }
        card.addView(TextView(this).apply {
            text = "Conversa"; textSize = 21f; setTextColor(white); typeface = Typeface.DEFAULT_BOLD
        })
        card.addView(TextView(this).apply {
            text = "Comandos, respostas e atividades"; textSize = 10f; setTextColor(muted); setPadding(0, dp(1), 0, dp(8))
        })
        val scroll = ScrollView(this).apply {
            isFillViewport = true
            background = rounded(inner, 1, 0xFF28435A.toInt())
        }
        transcript = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), dp(10), dp(10), dp(10))
        }
        scroll.addView(transcript)
        card.addView(scroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        val bottom = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL; setPadding(0, dp(8), 0, 0) }
        input = EditText(this).apply {
            hint = "Diga ou escreva para o JARVIS..."; setHintTextColor(muted); setTextColor(white)
            textSize = 13f; maxLines = 3; setPadding(dp(10), dp(7), dp(10), dp(7))
            background = rounded(inner, 2, 0xFF263F56.toInt())
        }
        bottom.addView(input, LinearLayout.LayoutParams(0, dp(44), 1f))
        sendButton = actionButton("Enviar", ::sendMessage)
        bottom.addView(sendButton, LinearLayout.LayoutParams(dp(82), dp(44)).apply { leftMargin = dp(7) })
        card.addView(bottom)
        return card
    }

    private fun sendMessage() {
        activeStreamCancellation?.let {
            it.cancel()
            setStatus("●  Cancelando geração neural...")
            sendButton.text = "Parando..."
            sendButton.isEnabled = false
            return
        }
        val text = input.text.toString().trim()
        if (text.isBlank()) return
        input.setText("")
        log.add("user", text)
        addLine("VOCÊ", text, violet)
        val local = handleLocalCommand(text)
        if (local != null) {
            finishAssistantMessage(local)
            return
        }
        val token = secrets.get("device_token").orEmpty()
        if (token.isBlank()) {
            val message = "O núcleo próprio ainda não está vinculado a este dispositivo. Abra Ajustes e faça o pareamento com o código gerado pelo servidor JARVIS. Não existe cadastro de provedor externo."
            finishAssistantMessage(message)
            return
        }
        setStatus("●  Núcleo adaptativo • avaliando complexidade...")
        reactorView?.setGenerating(true)
        reactorStatus?.text = "NÚCLEO NEURAL • PROCESSANDO SOLICITAÇÃO"
        val responseView = addStreamingLine()
        val streamed = StringBuilder()
        val supportsCancellation = !text.trimStart().startsWith("planejar:", ignoreCase = true)
        val cancellation = if (supportsCancellation) StreamCancellation() else null
        activeStreamCancellation = cancellation
        sendButton.text = if (supportsCancellation) "Parar" else "Aguarde"
        sendButton.isEnabled = supportsCancellation
        worker.execute {
            val result = runCatching {
                CoreApiClient(BuildConfig.JARVIS_CORE_URL, token, deviceId()).respondStream(
                    text,
                    onChunk = { chunk ->
                        streamed.append(chunk)
                        runOnUiThread { responseView.append(chunk) }
                    },
                    onProgress = { elapsedMs ->
                        runOnUiThread {
                            if (activeStreamCancellation != null) {
                                setStatus("●  Núcleo trabalhando • ${elapsedMs / 1000}s")
                                reactorStatus?.text = "NÚCLEO NEURAL • PROCESSANDO (${elapsedMs / 1000}s)"
                            }
                        }
                    },
                    cancellation = cancellation,
                    includeScreen = isScreenShareActive() && !text.trimStart().startsWith("planejar:", ignoreCase = true)
                )
            }
            runOnUiThread {
                activeStreamCancellation = null
                sendButton.text = "Enviar"
                sendButton.isEnabled = true
                reactorView?.setGenerating(false)
                if (result.isSuccess) {
                    neuralReady = true
                    reactorView?.setEngineReady(true)
                    reactorStatus?.text = "NÚCLEO NEURAL • RESPOSTA RECEBIDA"
                    reactorStatus?.setTextColor(cyan)
                    val answer = result.getOrThrow()
                    if (streamed.isEmpty()) responseView.text = answer
                    log.add("assistant", answer)
                    if (speakingEnabled && ttsReady) tts?.speak(answer, TextToSpeech.QUEUE_FLUSH, null, "jarvis-${System.currentTimeMillis()}")
                } else {
                    val failure = result.exceptionOrNull()
                    val cancelled = cancellation?.isCancelled() == true
                    reactorStatus?.text = if (cancelled) "NÚCLEO NEURAL • GERAÇÃO CANCELADA" else "NÚCLEO NEURAL • FALHA NA GERAÇÃO"
                    reactorStatus?.setTextColor(if (cancelled) muted else 0xFFFFB052.toInt())
                    val error = if (cancelled) "Geração cancelada. A resposta parcial não foi salva no histórico." else "Não consegui concluir a solicitação: ${failure?.message ?: "erro desconhecido"}"
                    if (streamed.isEmpty()) responseView.text = error else responseView.append("\n\n$error")
                }
                setStatus(when {
                    result.isSuccess -> "●  Resposta recebida do Núcleo JARVIS"
                    cancellation?.isCancelled() == true -> "●  Geração interrompida pelo usuário"
                    else -> "●  Falha no motor neural — verifique Ajustes"
                })
            }
        }
    }

    /** Safe built-in device commands; no arbitrary shell or hidden accessibility actions. */
    private fun handleLocalCommand(raw: String): String? {
        val command = raw.trim().lowercase(Locale.ROOT)
        if (command in listOf("oi jarvis", "olá jarvis", "ola jarvis", "bom dia jarvis", "boa tarde jarvis", "boa noite jarvis")) {
            return "Olá! O Centro de Controle está ativo. Estou pronto para receber sua próxima instrução."
        }
        if (command in listOf("que horas são", "que horas sao", "horas", "data de hoje", "qual a data de hoje")) {
            return java.text.SimpleDateFormat("EEEE, dd 'de' MMMM 'de' yyyy, HH:mm", Locale("pt", "BR")).format(java.util.Date())
        }
        val appMap = mapOf(
            "chrome" to "com.android.chrome", "whatsapp" to "com.whatsapp", "youtube" to "com.google.android.youtube",
            "roblox" to "com.roblox.client", "configurações" to "com.android.settings", "configuracoes" to "com.android.settings",
            "play store" to "com.android.vending"
        )
        if (command.startsWith("abrir ")) {
            val name = command.removePrefix("abrir ").trim()
            val pkg = appMap[name]
            if (pkg != null) {
                val launch = packageManager.getLaunchIntentForPackage(pkg)
                if (launch != null) {
                    startActivity(launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                    return "Abrindo $name."
                }
                return "Não encontrei $name instalado neste dispositivo."
            }
            return "Ainda não tenho um atalho autorizado para '$name'. Os atalhos disponíveis são Chrome, WhatsApp, YouTube, Roblox, Configurações e Play Store."
        }
        if (command in listOf("limpar conversa", "apagar conversa atual")) {
            AlertDialog.Builder(this).setMessage("Apagar todo o histórico salvo neste dispositivo?")
                .setPositiveButton("APAGAR") { _, _ -> log.clearAll(); renderHistory() }
                .setNegativeButton("CANCELAR", null).show()
            return "Confirmação solicitada para apagar o histórico."
        }
        return null
    }

    private fun addStreamingLine(): TextView {
        val group = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(0, dp(7), 0, dp(7)) }
        group.addView(TextView(this).apply {
            text = "JARVIS • RESPOSTA AO VIVO"; textSize = 10f; setTextColor(cyan)
            typeface = Typeface.DEFAULT_BOLD
        })
        val body = TextView(this).apply {
            text = ""; textSize = 13f; setTextColor(white); setPadding(0, dp(1), 0, 0)
        }
        group.addView(body)
        transcript.addView(group, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        return body
    }

    private fun finishAssistantMessage(text: String) {
        log.add("assistant", text)
        addLine("JARVIS", text, white)
        if (speakingEnabled && ttsReady) tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "jarvis-${System.currentTimeMillis()}")
    }

    private fun addLine(label: String, body: String, color: Int) {
        val group = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(0, dp(7), 0, dp(7)) }
        group.addView(TextView(this).apply {
            text = label; textSize = 10f; setTextColor(color); typeface = Typeface.DEFAULT_BOLD
        })
        group.addView(TextView(this).apply {
            text = body; textSize = 13f; setTextColor(white); setPadding(0, dp(1), 0, 0)
        })
        transcript.addView(group, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
    }

    private fun renderHistory() {
        transcript.removeAllViews()
        val history = log.recent(100)
        if (history.isEmpty()) addLine("JARVIS", "Estou ouvindo.", cyan)
        else history.forEach { addLine(if (it.role == "user") "VOCÊ" else "JARVIS", it.body, if (it.role == "user") violet else cyan) }
    }

    private fun toggleListening() {
        listeningEnabled = !listeningEnabled
        if (!listeningEnabled) {
            speechRecognizer?.cancel()
            setStatus("●  Microfone pausado")
        } else {
            setStatus("●  Pronto. Toque nas barras para falar.")
        }
        renderLeftTab()
    }

    private fun startVoiceCapture() {
        if (!listeningEnabled) return
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), REQUEST_MIC)
            return
        }
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            finishAssistantMessage("Este Android não disponibilizou um serviço de reconhecimento de voz.")
            return
        }
        speechRecognizer?.destroy()
        speechRecognizer = SpeechRecognizer.createSpeechRecognizer(this).also { recognizer ->
            recognizer.setRecognitionListener(object : RecognitionListener {
                override fun onReadyForSpeech(params: android.os.Bundle?) { setStatus("●  Pode falar agora") }
                override fun onBeginningOfSpeech() { setStatus("●  Ouvindo sua voz...") }
                override fun onRmsChanged(rmsdB: Float) {}
                override fun onBufferReceived(buffer: ByteArray?) {}
                override fun onEndOfSpeech() { setStatus("●  Processando voz...") }
                override fun onError(error: Int) { setStatus("●  Pronto. Toque no microfone para tentar novamente.") }
                override fun onResults(results: android.os.Bundle?) {
                    val spoken = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull().orEmpty()
                    if (spoken.isNotBlank()) { input.setText(spoken); sendMessage() }
                    setStatus("●  Pronto. Toque no microfone.")
                }
                override fun onPartialResults(partialResults: android.os.Bundle?) {}
                override fun onEvent(eventType: Int, params: android.os.Bundle?) {}
            })
            val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                putExtra(RecognizerIntent.EXTRA_LANGUAGE, "pt-BR")
                putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
            }
            recognizer.startListening(intent)
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        when (requestCode) {
            REQUEST_MIC -> {
                if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) startVoiceCapture()
                else setStatus("●  Permissão de microfone negada")
            }
            REQUEST_NOTIFICATIONS -> {
                if (pendingScreenShareAfterNotification) {
                    pendingScreenShareAfterNotification = false
                    if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) confirmScreenShare()
                    else showMessage("A permissão de notificação é necessária para manter o aviso permanente do compartilhamento visível. A captura não foi iniciada.")
                }
            }
        }
    }

    private fun pairDevice(code: String) {
        if (code.isBlank()) { showMessage("Informe o código de pareamento exibido pelo servidor privado JARVIS."); return }
        setStatus("●  Vinculando dispositivo...")
        worker.execute {
            val result = runCatching { CoreApiClient(BuildConfig.JARVIS_CORE_URL, "", deviceId()).pair(code) }
            runOnUiThread {
                result.onSuccess { token -> secrets.put("device_token", token); showMessage("Dispositivo vinculado ao Núcleo JARVIS."); updateCoreStatus() }
                    .onFailure { showMessage("Não foi possível vincular: ${it.message}") }
                setStatus(if (result.isSuccess) "●  Núcleo JARVIS online" else "●  Aguardando pareamento")
                renderLeftTab()
            }
        }
    }

    private fun refreshTurboRouterStatus() {
        val token = secrets.get("device_token").orEmpty()
        if (token.isBlank()) {
            turboRouterStatus?.text = "TurboRouter: vincule este dispositivo primeiro."
            return
        }
        healthWorker.execute {
            val result = runCatching { CoreApiClient(BuildConfig.JARVIS_CORE_URL, token, deviceId()).turboRouterStatus() }
            runOnUiThread {
                if (isFinishing) return@runOnUiThread
                result.onSuccess { status ->
                    val configured = status.optBoolean("configured", false)
                    val provider = status.optString("provider", "Ollama local")
                    val model = status.optString("model", "modelo local")
                    val family = status.optString("model_family", "").uppercase()
                    turboRouterStatus?.text = if (configured) {
                        "TurboRouter: CONECTADO\nPerfil: $family\nModelo: $model"
                    } else "TurboRouter: NÃO CONECTADO\nMotor ativo: $provider"
                }.onFailure { error ->
                    turboRouterStatus?.text = "TurboRouter: não foi possível consultar o status (${error.message ?: "erro de conexão"})."
                }
            }
        }
    }

    private fun connectTurboRouter(apiKey: String, modelFamily: String) {
        if (!apiKey.casefoldStartsWithSk()) {
            showMessage("Informe uma API Key TurboRouter iniciada por sk.")
            return
        }
        val token = secrets.get("device_token").orEmpty()
        if (token.isBlank()) {
            showMessage("Vincule este dispositivo ao Núcleo JARVIS antes de conectar o TurboRouter.")
            return
        }
        turboRouterStatus?.text = "TurboRouter: validando a chave e consultando o catálogo..."
        worker.execute {
            val result = runCatching {
                CoreApiClient(BuildConfig.JARVIS_CORE_URL, token, deviceId()).connectTurboRouter(apiKey, modelFamily)
            }
            runOnUiThread {
                result.onSuccess { response ->
                    val model = response.optString("model", "modelo confirmado")
                    turboRouterStatus?.text = "TurboRouter: CONECTADO\nPerfil: ${modelFamily.uppercase()}\nModelo: $model"
                    updateCoreStatus()
                    showMessage("TurboRouter conectado. Modelo confirmado pelo catálogo: $model. A chave foi armazenada criptografada no servidor.")
                }.onFailure { error ->
                    turboRouterStatus?.text = "TurboRouter: falha na conexão."
                    showMessage(error.message ?: "Não foi possível conectar o TurboRouter.")
                }
            }
        }
    }

    private fun switchTurboRouterModel(modelFamily: String) {
        val token = secrets.get("device_token").orEmpty()
        if (token.isBlank()) { showMessage("Vincule este dispositivo primeiro."); return }
        turboRouterStatus?.text = "TurboRouter: alterando para ${modelFamily.uppercase()}..."
        worker.execute {
            val result = runCatching { CoreApiClient(BuildConfig.JARVIS_CORE_URL, token, deviceId()).switchTurboRouterModel(modelFamily) }
            runOnUiThread {
                result.onSuccess { response ->
                    turboRouterStatus?.text = "TurboRouter: CONECTADO\nPerfil: ${modelFamily.uppercase()}\nModelo: ${response.optString("model", "confirmado")}" 
                    updateCoreStatus()
                }.onFailure { error ->
                    refreshTurboRouterStatus()
                    showMessage(error.message ?: "Não foi possível alterar o modelo TurboRouter.")
                }
            }
        }
    }

    private fun disconnectTurboRouter() {
        val token = secrets.get("device_token").orEmpty()
        if (token.isBlank()) { showMessage("Vincule este dispositivo primeiro."); return }
        AlertDialog.Builder(this)
            .setTitle("Usar motor local?")
            .setMessage("O JARVIS deixará de usar o TurboRouter e voltará ao Ollama local. A chave externa será removida da configuração ativa.")
            .setNegativeButton("Cancelar", null)
            .setPositiveButton("Usar local") { _, _ ->
                turboRouterStatus?.text = "Alternando para o motor local..."
                worker.execute {
                    val result = runCatching { CoreApiClient(BuildConfig.JARVIS_CORE_URL, token, deviceId()).disconnectTurboRouter() }
                    runOnUiThread {
                        result.onSuccess {
                            turboRouterStatus?.text = "TurboRouter desconectado. Motor local ativo."
                            updateCoreStatus()
                        }.onFailure { error -> showMessage(error.message ?: "Não foi possível ativar o motor local.") }
                    }
                }
            }.show()
    }

    private fun updateCoreStatus() {
        val paired = secrets.get("device_token").orEmpty().isNotBlank()
        val url = BuildConfig.JARVIS_CORE_URL
        val configured = url.startsWith("https://") && !url.contains("not-deployed.invalid")
        val generation = ++healthCheckGeneration
        if (::coreStatus.isInitialized) {
            coreStatus.text = "API JARVIS: ${if (configured) "VERIFICANDO" else "NÃO CONFIGURADA"}\nDispositivo: ${if (paired) "VINCULADO" else "NÃO VINCULADO"}\nMotor neural: consultando o servidor...\nMemória: local criptografada + memória de núcleo após pareamento"
        }
        if (!configured) {
            neuralReady = false
            reactorView?.setEngineReady(false)
            reactorStatus?.text = "NÚCLEO NEURAL • API NÃO CONFIGURADA"
            reactorStatus?.setTextColor(0xFFFFB052.toInt())
            setStatus("●  Endereço do Núcleo não configurado")
            return
        }

        setStatus("●  Verificando API e modelo do JARVIS...")
        reactorStatus?.text = "NÚCLEO NEURAL • VERIFICANDO CONEXÃO"
        healthWorker.execute {
            val result = runCatching {
                val client = CoreApiClient(url, secrets.get("device_token").orEmpty(), deviceId())
                val health = client.health()
                if (paired) {
                    runCatching { client.neuralStatus().optJSONObject("telemetry") }
                        .getOrNull()?.let { health.put("telemetry", it) }
                }
                health
            }
            runOnUiThread {
                if (generation != healthCheckGeneration || isFinishing) return@runOnUiThread
                result.onSuccess { health ->
                    val apiStatus = health.optString("status", "unknown")
                    val apiOnline = health.has("service")
                    val providerReachable = health.optBoolean("provider_reachable", false)
                    val modelInstalled = health.optBoolean("model_installed", health.optBoolean("model_ready", false))
                    val ready = health.optBoolean("model_ready", false)
                    val model = health.optString("model", "modelo não informado")
                    val activeProviderLabel = health.optString("provider_label", if (health.optString("provider") == "openai_compatible") "Provedor online" else "Ollama local")
                    val modelSetup = health.optJSONObject("model_setup")
                    val setupState = modelSetup?.optString("state", "unknown") ?: "unknown"
                    val setupMessage = modelSetup?.optString("message", "")?.takeIf { it.isNotBlank() }.orEmpty()
                    visionReady = health.optBoolean("vision_model_ready", false)
                    val visionModel = health.optString("vision_model", "não configurado")
                    val visionSetup = health.optJSONObject("vision_setup")
                    val visionSetupState = visionSetup?.optString("state", "unknown") ?: "unknown"
                    visionSetupMessage = visionSetup?.optString("message", "")?.takeIf { it.isNotBlank() }.orEmpty()
                    val visionSetupLabel = when (visionSetupState) {
                        "waiting_ollama" -> "AGUARDANDO OLLAMA"
                        "checking_model" -> "VERIFICANDO MODELO"
                        "downloading_model" -> "BAIXANDO MODELO"
                        "verifying_model" -> "VALIDANDO INSTALAÇÃO"
                        "pull_failed" -> "FALHA NO DOWNLOAD"
                        "startup_timeout" -> "TEMPO ESGOTADO"
                        "ollama_unreachable" -> "OLLAMA INDISPONÍVEL"
                        "model_verify_failed" -> "MODELO NÃO CONFIRMADO"
                        else -> ""
                    }
                    val setupLabel = when (setupState) {
                        "waiting_ollama" -> "AGUARDANDO OLLAMA"
                        "checking_model" -> "VERIFICANDO MODELO"
                        "downloading_model" -> "BAIXANDO MODELO"
                        "verifying_model" -> "VALIDANDO INSTALAÇÃO"
                        "pull_failed" -> "FALHA NO DOWNLOAD"
                        "startup_timeout" -> "TEMPO DE INICIALIZAÇÃO ESGOTADO"
                        "ollama_unreachable" -> "OLLAMA INDISPONÍVEL"
                        "model_verify_failed" -> "MODELO NÃO CONFIRMADO"
                        else -> ""
                    }
                    val telemetry = health.optJSONObject("telemetry")
                    val telemetryLabel = if (telemetry != null) {
                        "\nGerações (janela ${telemetry.optInt("window_size", 0)}): ${telemetry.optInt("successes", 0)} OK / ${telemetry.optInt("failures", 0)} falhas / ${telemetry.optInt("cancellations", 0)} canceladas" +
                            "\nLatência média/P95: ${telemetry.optLong("average_generation_ms", 0)} / ${telemetry.optLong("p95_generation_ms", 0)} ms" +
                            "\nFila na última solicitação: ${telemetry.optLong("last_queue_wait_ms", 0)} ms" +
                            "\nFila atual: ${telemetry.optInt("pending_generations", 0)} pendentes / limite ${telemetry.optInt("max_pending_requests", 2)}"
                    } else if (paired) "\nTelemetria: aguardando resposta autenticada" else "\nTelemetria: pareie o dispositivo para consultar"
                    neuralReady = ready
                    reactorView?.setEngineReady(ready)
                    reactorStatus?.text = when {
                        ready -> "NÚCLEO NEURAL • PRONTO"
                        setupLabel.isNotBlank() -> "NÚCLEO NEURAL • $setupLabel"
                        providerReachable && !modelInstalled -> "NÚCLEO NEURAL • MODELO AUSENTE"
                        else -> "NÚCLEO NEURAL • SERVIÇO INDISPONÍVEL"
                    }
                    reactorStatus?.setTextColor(if (ready) cyan else 0xFFFFB052.toInt())
                    val serviceLabel = if (apiOnline) "ONLINE" else "SEM RESPOSTA"
                    val providerLabel = if (providerReachable) "$activeProviderLabel ACESSÍVEL" else "$activeProviderLabel INDISPONÍVEL"
                    val modelLabel = when {
                        ready -> "PRONTO"
                        setupLabel.isNotBlank() -> setupLabel
                        providerReachable && !modelInstalled -> "NÃO INSTALADO"
                        else -> "INDISPONÍVEL"
                    }
                    if (::coreStatus.isInitialized) {
                        val setupDetail = if (setupMessage.isNotBlank() && !ready) "\nInicialização: $setupMessage" else ""
                        val visionLabel = when {
                            visionReady -> "PRONTO"
                            visionSetupLabel.isNotBlank() -> visionSetupLabel
                            health.optBoolean("vision_model_configured", false) -> "MODELO VISUAL NÃO INSTALADO"
                            else -> "NÃO CONFIGURADO (OLLAMA_VISION_MODEL)"
                        }
                        coreStatus.text = "API JARVIS: $serviceLabel\nServiço de inferência: $providerLabel\nModelo: $model\nMotor neural: $modelLabel ($apiStatus)$setupDetail\nModelo visual: $visionModel • $visionLabel$telemetryLabel\nDispositivo: ${if (paired) "VINCULADO" else "NÃO VINCULADO"}\nMemória: local criptografada + memória de núcleo após pareamento"
                    }
                    screenShareStatus?.text = screenShareLabel()
                    setStatus(if (ready) "●  Motor neural pronto" else "●  API conectada; modelo ainda indisponível")
                }.onFailure { error ->
                    neuralReady = false
                    visionReady = false
                    reactorView?.setEngineReady(false)
                    reactorStatus?.text = "NÚCLEO NEURAL • SEM CONEXÃO COM A API"
                    reactorStatus?.setTextColor(0xFFFF7B7B.toInt())
                    if (::coreStatus.isInitialized) {
                        coreStatus.text = "API JARVIS: SEM CONEXÃO\nMotor neural: NÃO VERIFICADO\nDispositivo: ${if (paired) "VINCULADO" else "NÃO VINCULADO"}\nDetalhe: ${error.message ?: error.javaClass.simpleName}"
                    }
                    setStatus("●  Não foi possível verificar o motor neural")
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        if (::secrets.isInitialized) updateCoreStatus()
        screenShareStatus?.text = screenShareLabel()
        healthHandler.removeCallbacks(healthRefresh)
        healthHandler.postDelayed(healthRefresh, 15_000L)
    }

    override fun onPause() {
        healthHandler.removeCallbacks(healthRefresh)
        super.onPause()
    }

    private fun showHistory() {
        val history = log.recent(250)
        val body = if (history.isEmpty()) "Nenhuma conversa salva." else history.joinToString("\n\n") { "${it.role.uppercase()}: ${it.body}" }
        AlertDialog.Builder(this).setTitle("Histórico de conversas").setMessage(body)
            .setNeutralButton("APAGAR TUDO") { _, _ ->
                AlertDialog.Builder(this).setMessage("Apagar todas as conversas locais?")
                    .setPositiveButton("APAGAR") { _, _ -> log.clearAll(); renderHistory() }
                    .setNegativeButton("CANCELAR", null).show()
            }.setPositiveButton("FECHAR", null).show()
    }

    private fun isScreenShareActive(): Boolean = getSharedPreferences(
        ScreenShareService.PREFS_SCREEN, MODE_PRIVATE
    ).getBoolean(ScreenShareService.KEY_ACTIVE, false)

    private fun screenShareLabel(): String {
        val prefs = getSharedPreferences(ScreenShareService.PREFS_SCREEN, MODE_PRIVATE)
        if (!prefs.getBoolean(ScreenShareService.KEY_ACTIVE, false)) {
            return if (visionReady) "VISÃO COMPUTACIONAL • PRONTA PARA COMPARTILHAR"
            else if (visionSetupMessage.isNotBlank()) "VISÃO COMPUTACIONAL • ${visionSetupMessage.take(90)}"
            else "VISÃO COMPUTACIONAL • AGUARDANDO MODELO VISUAL NO SERVIDOR"
        }
        val error = prefs.getString(ScreenShareService.KEY_LAST_ERROR, "").orEmpty()
        return if (error.isNotBlank()) "COMPARTILHAMENTO ATIVO • ERRO: ${error.take(72)}" else "TELA COMPARTILHADA • QUADROS ENVIADOS AO NÚCLEO"
    }

    private fun requestScreenShare() {
        if (secrets.get("device_token").orEmpty().isBlank()) {
            showMessage("Vincule este dispositivo ao Núcleo JARVIS em Ajustes antes de compartilhar a tela.")
            return
        }
        if (!visionReady) {
            showMessage(
                "O compartilhamento está implementado, mas o servidor ainda não tem um modelo visual multimodal pronto. Configure OLLAMA_VISION_MODEL com um modelo compatível e instale esse modelo no Ollama. O JARVIS não vai fingir que consegue enxergar com o modelo de texto atual."
            )
            return
        }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            pendingScreenShareAfterNotification = true
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQUEST_NOTIFICATIONS)
            return
        }
        confirmScreenShare()
    }

    private fun confirmScreenShare() {
        AlertDialog.Builder(this)
            .setTitle("Compartilhar a tela com JARVIS?")
            .setMessage(
                "O Android pedirá autorização de captura. Enquanto estiver ativo, o JARVIS enviará quadros reduzidos da tela ao seu Núcleo privado para analisar Roblox, TikTok ou o aplicativo aberto. Os quadros ficam apenas em memória por poucos segundos e não são salvos no histórico. A notificação permanente e o indicador do Android permanecem visíveis. Não compartilhe senhas, pagamentos ou conversas privadas."
            )
            .setPositiveButton("CONTINUAR") { _, _ ->
                val manager = getSystemService(MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
                startActivityForResult(manager.createScreenCaptureIntent(), REQUEST_SCREEN_CAPTURE)
            }
            .setNegativeButton("CANCELAR", null)
            .show()
    }

    private fun stopScreenShare() {
        startService(Intent(this, ScreenShareService::class.java).setAction(ScreenShareService.ACTION_STOP))
        screenShareStatus?.text = "ENCERRANDO COMPARTILHAMENTO..."
        setStatus("●  Encerrando captura da tela")
        Handler(Looper.getMainLooper()).postDelayed({
            if (currentTab == TAB_CORE) renderLeftTab()
        }, 400L)
    }

    private fun enableOverlay() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && !android.provider.Settings.canDrawOverlays(this)) {
            startActivity(Intent(android.provider.Settings.ACTION_MANAGE_OVERLAY_PERMISSION, android.net.Uri.parse("package:$packageName")))
            showMessage("Ative Permitir sobreposição para JARVIS e volte ao aplicativo.")
            return
        }
        val intent = Intent(this, OverlayService::class.java)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(intent) else startService(intent)
        moveTaskToBack(true)
    }

    private fun String.casefoldStartsWithSk(): Boolean = trim().startsWith("sk", ignoreCase = true)

    private fun actionButton(label: String, action: () -> Unit) = Button(this).apply {
        text = label; textSize = 10f; isAllCaps = false; setTextColor(cyan)
        background = rounded(0xFF112942.toInt(), 3, 0xFF1D4966.toInt())
        setOnClickListener { action() }
    }

    private fun rounded(color: Int, radius: Int, stroke: Int) = GradientDrawable().apply {
        setColor(color); cornerRadius = dp(radius).toFloat(); setStroke(dp(1), stroke)
    }
    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()
    private fun setStatus(text: String) { if (::statusText.isInitialized) statusText.text = text }
    private fun showMessage(text: String) = AlertDialog.Builder(this).setMessage(text).setPositiveButton("OK", null).show()
    private fun deviceId(): String = getSharedPreferences("jarvis_device", MODE_PRIVATE).getString("id", null)
        ?: UUID.randomUUID().toString().also { getSharedPreferences("jarvis_device", MODE_PRIVATE).edit().putString("id", it).apply() }

    override fun onInit(status: Int) {
        ttsReady = status == TextToSpeech.SUCCESS
        if (ttsReady) tts?.language = Locale("pt", "BR")
    }

    override fun onDestroy() {
        healthHandler.removeCallbacks(healthRefresh)
        activeStreamCancellation?.cancel()
        activeStreamCancellation = null
        runCatching { speechRecognizer?.destroy() }
        runCatching { tts?.stop(); tts?.shutdown() }
        worker.shutdownNow()
        healthWorker.shutdownNow()
        super.onDestroy()
    }

    companion object {
        private const val TAB_CORE = 0
        private const val TAB_SETTINGS = 1
        private const val TAB_FILES = 2
        private const val REQUEST_MIC = 7101
        private const val REQUEST_FILE_IMPORT = 7201
        private const val REQUEST_FILE_EXPORT = 7202
        private const val REQUEST_SCREEN_CAPTURE = 7301
        private const val REQUEST_NOTIFICATIONS = 7302
    }
}
