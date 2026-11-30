package com.processorfreedom.pffireworks.library

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** What the TV shows for one product. */
data class Product(
    val codes: List<String>,
    val name: String,
    /** Path of the video relative to the PFFireworks folder, e.g. `videos/BP2453__Light Brigade.mp4`. */
    val video: String,
    val brand: String = "",
    val category: String = "",
    val shots: Int? = null,
    val price: String = "",
    val description: String = "",
    val effects: List<String> = emptyList(),
    val duration: Double? = null,
    /** A demo from the shared catalogue instead of the drive: an https video file (mp4 / HLS), … */
    val stream: String = "",
    /** … or a YouTube video id, played in YouTube's own embedded player, … */
    val youtube: String = "",
    /** … or a Vimeo / Wistia player address (built by the app from the video's id), played in a web view. */
    val embed: String = "",
) {
    val keys: Set<String> get() = codes.map(Barcode::matchKey).filter { it.isNotEmpty() }.toSet()
}

data class StoreInfo(
    val name: String = "PF Fireworks",
    val tagline: String = "Every product. Every demo. On demand.",
)

data class DisplaySettings(
    val muted: Boolean = false,
    val showPrice: Boolean = true,
    /** Seconds without a scan before random demos play on mute. 0 turns showcase mode off. */
    val showcaseAfterSeconds: Int = 90,
)

data class Catalog(
    val store: StoreInfo = StoreInfo(),
    val settings: DisplaySettings = DisplaySettings(),
    val products: List<Product> = emptyList(),
)

/** Reads `catalog.json` (written by the drive builder) or a hand-made `catalog.csv`. */
object CatalogParser {
    private val json = Json { ignoreUnknownKeys = true; isLenient = true; coerceInputValues = true }

    @Serializable
    private data class JsonCatalog(
        val version: Int = 1,
        val store: JsonStore = JsonStore(),
        val settings: JsonSettings = JsonSettings(),
        val products: List<JsonProduct> = emptyList(),
    )

    @Serializable
    private data class JsonStore(val name: String = "", val tagline: String = "")

    @Serializable
    private data class JsonSettings(
        val muted: Boolean = false,
        val showPrice: Boolean = true,
        val showcaseAfterSeconds: Int = 90,
    )

    @Serializable
    private data class JsonProduct(
        val codes: List<String> = emptyList(),
        val name: String = "",
        val video: String = "",
        val brand: String = "",
        val category: String = "",
        val shots: Int? = null,
        val price: String = "",
        val description: String = "",
        val effects: List<String> = emptyList(),
        val duration: Double? = null,
    )

    fun parseJson(text: String): Catalog {
        val parsed = json.decodeFromString(JsonCatalog.serializer(), text)
        val defaults = StoreInfo()
        return Catalog(
            store = StoreInfo(
                name = parsed.store.name.ifBlank { defaults.name },
                tagline = parsed.store.tagline.ifBlank { defaults.tagline },
            ),
            settings = DisplaySettings(
                muted = parsed.settings.muted,
                showPrice = parsed.settings.showPrice,
                showcaseAfterSeconds = parsed.settings.showcaseAfterSeconds.coerceAtLeast(0),
            ),
            products = parsed.products
                .filter { it.name.isNotBlank() && it.video.isNotBlank() && it.codes.isNotEmpty() }
                .map {
                    Product(
                        codes = it.codes, name = it.name.trim(), video = it.video.trim().replace('\\', '/'),
                        brand = it.brand, category = it.category, shots = it.shots, price = it.price,
                        description = it.description, effects = it.effects, duration = it.duration,
                    )
                },
        )
    }

    /** CSV columns: codes, name, video, brand, category, shots, price, description, effects. */
    fun parseCsv(text: String): Catalog {
        val rows = Csv.parse(text.removePrefix("﻿"))
        if (rows.isEmpty()) return Catalog()
        val header = rows.first().map { it.trim().lowercase() }
        fun idx(vararg names: String) = names.firstNotNullOfOrNull { n -> header.indexOf(n).takeIf { it >= 0 } }
        val iCodes = idx("codes", "code", "upc", "barcode", "sku")
        val iName = idx("name", "product")
        val iVideo = idx("video", "file")
        if (iCodes == null || iName == null || iVideo == null) return Catalog()
        val iBrand = idx("brand"); val iCat = idx("category"); val iShots = idx("shots")
        val iPrice = idx("price"); val iDesc = idx("description"); val iFx = idx("effects")
        fun List<String>.at(i: Int?) = if (i != null && i < size) this[i].trim() else ""
        val products = rows.drop(1).mapNotNull { row ->
            val codes = row.at(iCodes).split(Regex("[,;|\\n]+")).map { it.trim() }.filter { it.isNotEmpty() }
            val name = row.at(iName)
            val video = row.at(iVideo).replace('\\', '/')
            if (codes.isEmpty() || name.isEmpty() || video.isEmpty()) return@mapNotNull null
            Product(
                codes = codes, name = name, video = video, brand = row.at(iBrand), category = row.at(iCat),
                shots = Regex("\\d+").find(row.at(iShots))?.value?.toIntOrNull(), price = row.at(iPrice),
                description = row.at(iDesc),
                effects = row.at(iFx).split(',').map { it.trim() }.filter { it.isNotEmpty() },
            )
        }
        return Catalog(products = products)
    }
}

/** Minimal RFC 4180 CSV reader (quoted fields, doubled quotes, newlines in quotes). */
internal object Csv {
    fun parse(text: String): List<List<String>> {
        val rows = mutableListOf<List<String>>()
        var row = mutableListOf<String>()
        val field = StringBuilder()
        var quoted = false
        var i = 0
        while (i < text.length) {
            val c = text[i]
            when {
                quoted && c == '"' && i + 1 < text.length && text[i + 1] == '"' -> { field.append('"'); i++ }
                c == '"' -> quoted = !quoted
                !quoted && c == ',' -> { row.add(field.toString()); field.clear() }
                !quoted && (c == '\n' || c == '\r') -> {
                    if (c == '\r' && i + 1 < text.length && text[i + 1] == '\n') i++
                    row.add(field.toString()); field.clear()
                    if (row.any { it.isNotBlank() }) rows.add(row)
                    row = mutableListOf()
                }
                else -> field.append(c)
            }
            i++
        }
        row.add(field.toString())
        if (row.any { it.isNotBlank() }) rows.add(row)
        return rows
    }
}
