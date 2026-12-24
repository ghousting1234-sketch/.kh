package com.jarvis.genesis

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.nio.ByteBuffer
import java.nio.charset.StandardCharsets
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Local conversation storage. Message bodies are encrypted with an Android Keystore AES-GCM key. */
class ChatLogStore(context: Context) : SQLiteOpenHelper(context, "jarvis_chat.db", null, 1) {
    data class Message(val role: String, val body: String, val createdAt: Long)

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, body BLOB NOT NULL, created_at INTEGER NOT NULL)")
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        // Forward-only migrations are added here; never silently drop user conversations.
    }

    fun add(role: String, body: String) {
        val values = ContentValues().apply {
            put("role", role)
            put("body", encrypt(body))
            put("created_at", System.currentTimeMillis())
        }
        writableDatabase.insertOrThrow("messages", null, values)
    }

    fun recent(limit: Int = 100): List<Message> {
        val result = mutableListOf<Message>()
        readableDatabase.query("messages", arrayOf("role", "body", "created_at"), null, null, null, null,
            "id DESC", limit.coerceIn(1, 500).toString()).use { cursor ->
            while (cursor.moveToNext()) {
                val decrypted = runCatching { decrypt(cursor.getBlob(1)) }.getOrNull() ?: "[mensagem não pôde ser descriptografada]"
                result += Message(cursor.getString(0), decrypted, cursor.getLong(2))
            }
        }
        return result.asReversed()
    }

    fun clearAll() = writableDatabase.delete("messages", null, null)

    private fun encrypt(value: String): ByteArray {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        val encrypted = cipher.doFinal(value.toByteArray(StandardCharsets.UTF_8))
        return ByteBuffer.allocate(4 + cipher.iv.size + encrypted.size)
            .putInt(cipher.iv.size).put(cipher.iv).put(encrypted).array()
    }

    private fun decrypt(payload: ByteArray): String {
        val buffer = ByteBuffer.wrap(payload)
        val ivSize = buffer.int
        require(ivSize in 12..16 && ivSize <= buffer.remaining()) { "Invalid encrypted message" }
        val iv = ByteArray(ivSize).also(buffer::get)
        val encrypted = ByteArray(buffer.remaining()).also(buffer::get)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(128, iv))
        return String(cipher.doFinal(encrypted), StandardCharsets.UTF_8)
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

    companion object { private const val KEY_ALIAS = "jarvis_genesis_chat_v1" }
}
