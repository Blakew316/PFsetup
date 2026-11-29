package com.processorfreedom.pffireworks.library

import android.content.Context
import org.json.JSONObject

/**
 * Barcodes that staff linked to products from the phone ("this box is Light Brigade").
 *
 * Stored on the TV box, keyed by barcode match key and pointing at the product's video
 * path, so links survive restarts and drive reloads as long as the video stays on the drive.
 */
class LinkStore(context: Context) {
    private val prefs = context.getSharedPreferences("links", Context.MODE_PRIVATE)

    fun videoFor(code: String): String? = Barcode.matchKey(code).takeIf { it.isNotEmpty() }?.let { prefs.getString(it, null) }

    fun link(code: String, video: String) {
        val key = Barcode.matchKey(code)
        if (key.isNotEmpty()) prefs.edit().putString(key, video).apply()
    }

    val count: Int get() = prefs.all.size

    fun export(): JSONObject = JSONObject(prefs.all.mapValues { it.value.toString() })
}
