package com.processorfreedom.pffireworks.library

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File

/** One product in the shared PF catalogue. [kind] is "youtube" (video = id), "url" (video = link) or "". */
data class CatalogEntry(
    val name: String,
    val brand: String,
    val category: String,
    val sku: String,
    val video: String,
    val kind: String,
)

/**
 * The shared PF catalogue (every product and barcode PF knows), downloaded by the TV itself so
 * scans work with no drive. Codes are stored by [Barcode.matchKey], the same rules the drive uses.
 */
class SharedCatalog private constructor(
    val syncedAt: String,
    val entries: List<CatalogEntry>,
    private val codes: Map<String, Int>,
) {
    val size: Int get() = entries.size

    fun find(scanned: String): CatalogEntry? =
        Barcode.matchKey(scanned).takeIf { it.isNotEmpty() }?.let(codes::get)?.let(entries::getOrNull)

    companion object {
        const val FORMAT = 1
        private val json = Json { ignoreUnknownKeys = true; isLenient = true }

        @Serializable
        private data class Wire(
            val format: Int = 0,
            @SerialName("synced_at") val syncedAt: String = "",
            val products: List<List<String?>> = emptyList(),
            val codes: Map<String, Int> = emptyMap(),
        )

        /** Reads catalog.json; null if it is damaged or a format this app doesn't know. */
        fun parse(text: String): SharedCatalog? = runCatching {
            val file = json.decodeFromString(Wire.serializer(), text)
            if (file.format != FORMAT) return null
            val entries = file.products.map { row ->
                fun at(i: Int) = row.getOrNull(i)?.trim().orEmpty()
                CatalogEntry(name = at(0), brand = at(1), category = at(2), sku = at(3), video = at(4), kind = at(5))
            }
            SharedCatalog(file.syncedAt, entries, file.codes)
        }.getOrNull()
    }
}

/**
 * Keeps a copy of the shared catalogue on the TV box: read from disk at start (so a store with no
 * internet still scans), then refreshed from the server. Only a download that parses replaces it.
 */
class CatalogSync(private val dir: File, private val url: String, private val client: OkHttpClient) {
    sealed interface Download {
        data class Updated(val catalog: SharedCatalog) : Download
        data object Unchanged : Download
        data object Failed : Download
    }

    private val file = File(dir, "shared-catalog.json")
    private val etagFile = File(dir, "shared-catalog.etag")

    /** The last copy saved on this box, or null. Blocking. */
    fun cached(): SharedCatalog? = runCatching { if (file.exists()) SharedCatalog.parse(file.readText()) else null }.getOrNull()

    /** Downloads the catalogue if it changed since the saved copy. Blocking. */
    fun download(): Download = runCatching {
        val etag = if (file.exists() && etagFile.exists()) etagFile.readText().trim() else ""
        val request = Request.Builder().url(url).apply { if (etag.isNotEmpty()) header("If-None-Match", etag) }.build()
        client.newCall(request).execute().use { response ->
            if (response.code == 304) return Download.Unchanged
            if (!response.isSuccessful) return Download.Failed
            val text = response.body?.string() ?: return Download.Failed
            val catalog = SharedCatalog.parse(text) ?: return Download.Failed
            dir.mkdirs()
            val tmp = File(dir, "shared-catalog.json.tmp")
            tmp.writeText(text)
            if (!tmp.renameTo(file)) { file.delete(); tmp.renameTo(file) }
            response.header("ETag")?.let { etagFile.writeText(it) } ?: etagFile.delete()
            Download.Updated(catalog)
        }
    }.getOrElse { Download.Failed }
}
