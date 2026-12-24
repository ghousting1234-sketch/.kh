package com.jarvis.genesis

import android.content.ContentResolver
import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import java.io.ByteArrayOutputStream
import java.io.File
import java.nio.ByteBuffer
import java.nio.charset.StandardCharsets
import java.security.KeyStore
import java.security.MessageDigest
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import org.json.JSONArray
import org.json.JSONObject

/**
 * File Forge keeps only files explicitly selected through Android's Storage Access Framework.
 * Copies live in the app-private directory and are encrypted with an Android Keystore AES-GCM key.
 */
class FileForgeStore(context: Context) {
    data class FileRecord(val id: String, val name: String, val sizeBytes: Long)
    data class ImportResult(val imported: List<FileRecord>, val skipped: List<String>)

    private val appContext = context.applicationContext
    private val root = File(appContext.filesDir, "file-forge").apply { mkdirs() }

    @Synchronized
    fun list(): List<FileRecord> = storedFiles().mapNotNull { file ->
        val parsed = parseStored(file) ?: return@mapNotNull null
        FileRecord(parsed.first, parsed.second, file.length() - ENCRYPTION_OVERHEAD)
    }.sortedBy { it.name.lowercase(Locale.ROOT) }

    @Synchronized
    fun importSelected(resolver: ContentResolver, uris: List<Uri>): ImportResult {
        require(uris.isNotEmpty()) { "Nenhum arquivo foi selecionado." }
        val uniqueUris = uris.distinctBy(Uri::toString)
        val existing = list()
        require(existing.size + uniqueUris.size <= MAX_FILES) {
            "O File Forge aceita até $MAX_FILES arquivos. Remova alguns antes de importar."
        }
        val usedBytes = existing.sumOf { it.sizeBytes }
        val added = mutableListOf<FileRecord>()
        val skipped = mutableListOf<String>()
        var totalBytes = usedBytes

        for (uri in uniqueUris) {
            var label = "arquivo selecionado"
            var destination: File? = null
            try {
                label = displayName(resolver, uri)
                val safeName = safeFileName(label)
                val declaredSize = declaredSize(resolver, uri)
                if (declaredSize != null && declaredSize > MAX_FILE_BYTES) {
                    error("ultrapassa o limite de ${MAX_FILE_BYTES / 1024 / 1024} MB")
                }
                val input = resolver.openInputStream(uri) ?: error("o Android não conseguiu abrir o arquivo")
                val raw = input.use { stream ->
                    val output = ByteArrayOutputStream()
                    val buffer = ByteArray(DEFAULT_BUFFER_SIZE)
                    var fileBytes = 0
                    while (true) {
                        val count = stream.read(buffer)
                        if (count < 0) break
                        if (count == 0) continue
                        fileBytes += count
                        if (fileBytes > MAX_FILE_BYTES) error("ultrapassa o limite de ${MAX_FILE_BYTES / 1024 / 1024} MB")
                        if (totalBytes + fileBytes > MAX_TOTAL_BYTES) error("o armazenamento do File Forge atingiu o limite de ${MAX_TOTAL_BYTES / 1024 / 1024} MB")
                        output.write(buffer, 0, count)
                    }
                    output.toByteArray()
                }
                if (raw.isEmpty()) error("arquivo vazio não é importado")
                if (totalBytes + raw.size > MAX_TOTAL_BYTES) error("o armazenamento do File Forge atingiu o limite")
                val id = UUID.randomUUID().toString()
                val target = File(root, "${id}__${safeName}.jvenc")
                destination = target
                target.writeBytes(encrypt(raw))
                totalBytes += raw.size
                added += FileRecord(id, safeName, raw.size.toLong())
            } catch (error: Exception) {
                destination?.delete()
                skipped += "$label: ${error.message ?: "falha ao importar"}"
            }
        }
        return ImportResult(added, skipped)
    }

    @Synchronized
    fun remove(id: String): Boolean {
        require(ID_PATTERN.matches(id)) { "Identificador de arquivo inválido." }
        val target = storedFiles().firstOrNull { it.name.startsWith("${id}__") } ?: return false
        return target.delete()
    }

    @Synchronized
    fun writeZip(resolver: ContentResolver, destination: Uri): Int {
        val files = list()
        require(files.isNotEmpty()) { "O File Forge ainda não tem arquivos importados." }
        val output = resolver.openOutputStream(destination, "w") ?: error("Não foi possível abrir o destino escolhido.")
        output.use { stream ->
            ZipOutputStream(stream).use { zip ->
                val manifest = JSONArray()
                val usedNames = mutableSetOf<String>()
                for (record in files) {
                    val stored = storedFiles().firstOrNull { it.name.startsWith("${record.id}__") }
                        ?: error("O arquivo ${record.name} não está mais disponível.")
                    val plain = decrypt(stored.readBytes())
                    val entryName = uniqueZipName(safeFileName(record.name), usedNames)
                    zip.putNextEntry(ZipEntry(entryName))
                    zip.write(plain)
                    zip.closeEntry()
                    manifest.put(JSONObject()
                        .put("name", entryName)
                        .put("size_bytes", plain.size)
                        .put("sha256", sha256(plain)))
                }
                val details = JSONObject()
                    .put("format", "jarvis-file-forge-v1")
                    .put("created_at", SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX", Locale.US).format(Date()))
                    .put("files", manifest)
                zip.putNextEntry(ZipEntry("manifest.json"))
                zip.write(details.toString(2).toByteArray(StandardCharsets.UTF_8))
                zip.closeEntry()
                zip.finish()
            }
        }
        return files.size
    }

    private fun storedFiles(): List<File> = root.listFiles()
        ?.filter { it.isFile && it.name.endsWith(ENCRYPTED_SUFFIX) }
        ?: emptyList()

    private fun parseStored(file: File): Pair<String, String>? {
        val marker = file.name.indexOf("__")
        if (marker != 36 || !file.name.endsWith(ENCRYPTED_SUFFIX)) return null
        val id = file.name.substring(0, marker)
        if (!ID_PATTERN.matches(id)) return null
        val name = file.name.substring(marker + 2, file.name.length - ENCRYPTED_SUFFIX.length)
        return id to name
    }

    private fun displayName(resolver: ContentResolver, uri: Uri): String {
        resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) {
                val index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (index >= 0) cursor.getString(index)?.takeIf { it.isNotBlank() }?.let { return it }
            }
        }
        return uri.lastPathSegment?.substringAfterLast('/')?.takeIf { it.isNotBlank() } ?: "arquivo"
    }

    private fun declaredSize(resolver: ContentResolver, uri: Uri): Long? {
        resolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) {
                val index = cursor.getColumnIndex(OpenableColumns.SIZE)
                if (index >= 0 && !cursor.isNull(index)) return cursor.getLong(index)
            }
        }
        return null
    }

    private fun safeFileName(raw: String): String {
        val leaf = raw.substringAfterLast('/').substringAfterLast('\\')
        val cleaned = leaf.map { char ->
            if (char.code < 32 || char in "<>:\"|?*" || char == '/') '_' else char
        }.joinToString("").trim().trim('.').take(90)
        return cleaned.ifBlank { "arquivo" }
    }

    private fun uniqueZipName(candidate: String, used: MutableSet<String>): String {
        if (candidate != "manifest.json" && used.add(candidate)) return candidate
        val dot = candidate.lastIndexOf('.')
        val stem = if (dot > 0) candidate.substring(0, dot) else candidate
        val extension = if (dot > 0) candidate.substring(dot) else ""
        var index = 2
        while (true) {
            val next = "$stem-$index$extension"
            if (next != "manifest.json" && used.add(next)) return next
            index++
        }
    }

    private fun encrypt(raw: ByteArray): ByteArray {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        val encrypted = cipher.doFinal(raw)
        return ByteBuffer.allocate(4 + cipher.iv.size + encrypted.size)
            .putInt(cipher.iv.size).put(cipher.iv).put(encrypted).array()
    }

    private fun decrypt(payload: ByteArray): ByteArray {
        val buffer = ByteBuffer.wrap(payload)
        require(buffer.remaining() >= 4) { "Arquivo protegido inválido." }
        val ivSize = buffer.int
        require(ivSize in 12..16 && ivSize <= buffer.remaining()) { "Arquivo protegido inválido." }
        val iv = ByteArray(ivSize).also(buffer::get)
        val encrypted = ByteArray(buffer.remaining()).also(buffer::get)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(128, iv))
        return cipher.doFinal(encrypted)
    }

    private fun getOrCreateKey(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(KEY_ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setRandomizedEncryptionRequired(true)
            .build())
        return generator.generateKey()
    }

    private fun sha256(bytes: ByteArray): String = MessageDigest.getInstance("SHA-256")
        .digest(bytes).joinToString("") { "%02x".format(it.toInt() and 0xff) }

    companion object {
        private const val KEY_ALIAS = "jarvis_genesis_file_forge_v1"
        private const val ENCRYPTED_SUFFIX = ".jvenc"
        private const val ENCRYPTION_OVERHEAD = 4L + 12L + 16L
        private const val MAX_FILES = 20
        private const val MAX_FILE_BYTES = 2 * 1024 * 1024
        private const val MAX_TOTAL_BYTES = 20 * 1024 * 1024
        private val ID_PATTERN = Regex("^[0-9a-fA-F-]{36}$")
    }
}
