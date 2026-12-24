package com.jarvis.genesis

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.SocketTimeoutException
import java.net.URL
import java.util.concurrent.atomic.AtomicReference

/** User-controlled cancellation for a live streaming request. */
class StreamCancellation {
    private val activeConnection = AtomicReference<HttpURLConnection?>(null)
    private val activeThread = AtomicReference<Thread?>(null)
    @Volatile private var cancelled = false

    fun cancel() {
        cancelled = true
        activeConnection.get()?.disconnect()
        activeThread.get()?.interrupt()
    }

    internal fun attach(connection: HttpURLConnection) {
        activeThread.set(Thread.currentThread())
        activeConnection.set(connection)
        if (cancelled) {
            connection.disconnect()
            Thread.currentThread().interrupt()
        }
    }

    internal fun detach(connection: HttpURLConnection) {
        activeConnection.compareAndSet(connection, null)
        activeThread.compareAndSet(Thread.currentThread(), null)
    }

    internal fun isCancelled(): Boolean = cancelled
}

/** Client for our private JARVIS Core API. It does not expose third-party provider settings. */
class CoreApiClient(
    private val baseUrl: String,
    private val deviceToken: String,
    private val deviceId: String
) {
    fun pair(pairingCode: String): String {
        val response = request(
            path = "/v1/pair",
            body = JSONObject().put("pairing_code", pairingCode).put("device_id", deviceId),
            bearer = null,
            deviceHeader = deviceId
        )
        return response.getString("device_token")
    }

    fun reply(userText: String, includeScreen: Boolean = false): String {
        val response = request(
            path = "/v1/chat",
            body = JSONObject()
                .put("device_id", deviceId)
                .put("message", userText)
                .put("include_screen", includeScreen),
            bearer = deviceToken,
            deviceHeader = deviceId
        )
        return response.getString("response")
    }

    /** Streams each generated token into the caller instead of waiting for one large JSON body. */
    fun replyStream(
        userText: String,
        onChunk: (String) -> Unit,
        onProgress: (Long) -> Unit = {},
        cancellation: StreamCancellation? = null,
        includeScreen: Boolean = false
    ): String {
        val base = baseUrl.trim().trimEnd('/')
        require(base.startsWith("https://")) { "Endereço do Núcleo JARVIS ainda não foi configurado." }
        val connection = (URL(base + "/v1/chat/stream").openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = 12000
            readTimeout = 330000
            doOutput = true
            setRequestProperty("Content-Type", "application/json; charset=utf-8")
            setRequestProperty("Accept", "text/event-stream")
            setRequestProperty("Cache-Control", "no-cache")
            setRequestProperty("Authorization", "Bearer $deviceToken")
            setRequestProperty("X-Device-ID", deviceId)
        }
        cancellation?.attach(connection)
        val answer = StringBuilder()
        var completed = false
        try {
            if (cancellation?.isCancelled() == true) throw IllegalStateException("Geração cancelada pelo usuário.")
            val body = JSONObject()
                .put("device_id", deviceId)
                .put("message", userText)
                .put("include_screen", includeScreen)
            connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            val code = connection.responseCode
            if (code !in 200..299) {
                val raw = connection.errorStream?.bufferedReader()?.use { it.readText() }.orEmpty()
                val error = runCatching { JSONObject(raw) }.getOrElse { JSONObject() }
                val detail = error.optString("detail", "HTTP $code")
                val retryAfter = connection.getHeaderField("Retry-After")
                val suffix = if (code == 429 && !retryAfter.isNullOrBlank()) " Tente novamente em ${retryAfter}s." else ""
                throw IllegalStateException(detail + suffix)
            }
            connection.inputStream.bufferedReader(Charsets.UTF_8).use { reader ->
                while (true) {
                    val line = reader.readLine() ?: break
                    if (cancellation?.isCancelled() == true) throw IllegalStateException("Geração cancelada pelo usuário.")
                    if (!line.startsWith("data:")) continue
                    val event = runCatching { JSONObject(line.removePrefix("data:").trim()) }
                        .getOrElse { throw IllegalStateException("O Núcleo enviou um evento de resposta inválido.") }
                    when (event.optString("type")) {
                        "token" -> {
                            val chunk = event.optString("content")
                            if (chunk.isNotEmpty()) {
                                answer.append(chunk)
                                onChunk(chunk)
                            }
                        }
                        "progress" -> onProgress(event.optLong("elapsed_ms", 0L))
                        "done" -> completed = true
                        "error" -> throw IllegalStateException(event.optString("message", "Falha durante a geração."))
                    }
                }
            }
            if (!completed || answer.isBlank()) {
                throw IllegalStateException("A conexão terminou antes de o JARVIS concluir a resposta.")
            }
            return answer.toString().trim()
        } catch (timeout: SocketTimeoutException) {
            throw IllegalStateException(
                "O fluxo do Núcleo JARVIS ficou sem novos dados até o limite de leitura. A resposta incompleta não foi salva.",
                timeout
            )
        } finally {
            cancellation?.detach(connection)
            connection.disconnect()
        }
    }

    /** Explicit prefix keeps planning separate from normal free-form chat. */
    fun respond(userText: String, includeScreen: Boolean = false): String {
        val prefix = "planejar:"
        if (!userText.trimStart().startsWith(prefix, ignoreCase = true)) return reply(userText, includeScreen)
        val goal = userText.trimStart().substring(prefix.length).trim()
        require(goal.length >= 4) { "Use: planejar: descreva o objetivo" }
        val response = request(
            path = "/v1/reasoning/plan",
            body = JSONObject().put("goal", goal),
            bearer = deviceToken,
            deviceHeader = deviceId
        )
        val steps = response.optJSONArray("steps") ?: return "O núcleo não retornou etapas válidas."
        return buildString {
            append("PLANO JARVIS — ")
            append(response.optString("objective", goal))
            for (index in 0 until steps.length()) {
                val step = steps.optJSONObject(index) ?: continue
                append("\n\n").append(index + 1).append(". ")
                append(step.optString("title", "Etapa"))
                append("\n").append(step.optString("action", ""))
                append("\nVerificação: ").append(step.optString("verification", ""))
                if (step.optBoolean("requires_confirmation", false)) {
                    append("\n⚠ Requer sua confirmação antes de executar.")
                }
            }
            val risks = response.optJSONArray("risks")
            if (risks != null && risks.length() > 0) {
                append("\n\nRISCOS / DEPENDÊNCIAS:")
                for (index in 0 until risks.length()) append("\n• ").append(risks.optString(index))
            }
            val criteria = response.optJSONArray("completion_criteria")
            if (criteria != null && criteria.length() > 0) {
                append("\n\nCONCLUSÃO:")
                for (index in 0 until criteria.length()) append("\n• ").append(criteria.optString(index))
            }
        }
    }

    fun respondStream(
        userText: String,
        onChunk: (String) -> Unit,
        onProgress: (Long) -> Unit = {},
        cancellation: StreamCancellation? = null,
        includeScreen: Boolean = false
    ): String {
        val prefix = "planejar:"
        if (userText.trimStart().startsWith(prefix, ignoreCase = true)) {
            return respond(userText)
        }
        return replyStream(userText, onChunk, onProgress, cancellation, includeScreen)
    }

    fun uploadScreenFrame(imageBase64: String): JSONObject = request(
        path = "/v1/vision/frame",
        body = JSONObject().put("device_id", deviceId).put("image_base64", imageBase64),
        bearer = deviceToken,
        deviceHeader = deviceId,
        connectTimeoutMs = 8000,
        readTimeoutMs = 10000
    )

    fun stopScreenShare(): JSONObject = request(
        path = "/v1/vision/stop",
        body = JSONObject().put("device_id", deviceId),
        bearer = deviceToken,
        deviceHeader = deviceId,
        connectTimeoutMs = 5000,
        readTimeoutMs = 6000
    )

    fun health(): JSONObject = request(
        path = "/health", body = null, bearer = null, deviceHeader = null,
        connectTimeoutMs = 5000, readTimeoutMs = 6000
    )

    fun neuralStatus(): JSONObject = request(
        path = "/v1/neural/status", body = null, bearer = deviceToken, deviceHeader = deviceId,
        connectTimeoutMs = 5000, readTimeoutMs = 6000
    )

    fun turboRouterStatus(): JSONObject = request(
        path = "/v1/device/turborouter", body = null, bearer = deviceToken, deviceHeader = deviceId,
        connectTimeoutMs = 8000, readTimeoutMs = 12000
    )

    fun connectTurboRouter(apiKey: String, modelFamily: String): JSONObject = request(
        path = "/v1/device/turborouter/connect",
        body = JSONObject().put("api_key", apiKey).put("model_family", modelFamily.lowercase()),
        bearer = deviceToken, deviceHeader = deviceId,
        connectTimeoutMs = 10000, readTimeoutMs = 20000
    )

    fun switchTurboRouterModel(modelFamily: String): JSONObject = request(
        path = "/v1/device/turborouter/model",
        body = JSONObject().put("model_family", modelFamily.lowercase()),
        bearer = deviceToken, deviceHeader = deviceId,
        connectTimeoutMs = 10000, readTimeoutMs = 20000
    )

    fun disconnectTurboRouter(): JSONObject = request(
        path = "/v1/device/turborouter/disconnect",
        body = JSONObject(), bearer = deviceToken, deviceHeader = deviceId,
        connectTimeoutMs = 8000, readTimeoutMs = 15000
    )

    private fun request(
        path: String,
        body: JSONObject?,
        bearer: String?,
        deviceHeader: String?,
        connectTimeoutMs: Int = 12000,
        readTimeoutMs: Int = 390000
    ): JSONObject {
        val base = baseUrl.trim().trimEnd('/')
        require(base.startsWith("https://")) { "Endereço do Núcleo JARVIS ainda não foi configurado." }
        val connection = (URL(base + path).openConnection() as HttpURLConnection).apply {
            requestMethod = if (body == null) "GET" else "POST"
            connectTimeout = connectTimeoutMs
            readTimeout = readTimeoutMs
            if (body != null) {
                doOutput = true
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
            if (!bearer.isNullOrBlank()) setRequestProperty("Authorization", "Bearer $bearer")
            if (!deviceHeader.isNullOrBlank()) setRequestProperty("X-Device-ID", deviceHeader)
        }
        try {
            if (body != null) connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val raw = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
            val json = runCatching { JSONObject(raw) }.getOrElse { JSONObject() }
            if (code !in 200..299) {
                val detail = json.optString("detail", "HTTP $code")
                val retryAfter = connection.getHeaderField("Retry-After")
                val suffix = if (code == 429 && !retryAfter.isNullOrBlank()) " Tente novamente em ${retryAfter}s." else ""
                throw IllegalStateException(detail + suffix)
            }
            return json
        } catch (timeout: SocketTimeoutException) {
            throw IllegalStateException(
                "O Núcleo JARVIS demorou mais que o limite de conexão do aplicativo. A solicitação não foi repetida automaticamente.",
                timeout
            )
        } finally {
            connection.disconnect()
        }
    }
}
