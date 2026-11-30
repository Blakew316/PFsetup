package com.processorfreedom.pffireworks.pairing

import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonObject
import java.security.SecureRandom

/**
 * Phone ⇄ TV messages over a Supabase Realtime broadcast channel (Phoenix protocol, vsn 1.0.0).
 *
 * The channel name contains a 128-bit random room secret shown only in the TV's
 * pairing QR code; knowing it is what "paired" means. Messages carry barcodes and
 * product names only. The same protocol is implemented in web/app.js.
 *
 *  phone → tv  `ping` {}                       phone opened / reconnected
 *  tv → phone  `hello` {store, demos}          reply to ping, and on TV start
 *  phone → tv  `scan` {id, code}
 *  tv → phone  `result` {id, code, found, name?, brand?, category?, reason?}   reason "cant-stream": the phone plays it
 *  phone → tv  `list` {}                       ask for the drive's products (to link a barcode)
 *  tv → phone  `products` {page, pages, items: [{v, n, b, c}]}
 *  phone → tv  `link` {id, code, video}        this barcode is that product; TV saves and plays it
 */
object PairingProtocol {
    const val TOPIC_PREFIX = "realtime:pf-pair-"

    fun newRoom(): String {
        val bytes = ByteArray(16).also { SecureRandom().nextBytes(it) }
        return bytes.joinToString("") { "%02x".format(it) }
    }

    fun topic(room: String) = TOPIC_PREFIX + room

    /** URL encoded in the pairing QR code; the phone app reads the room from the fragment (never sent to servers). */
    @Suppress("UNUSED_PARAMETER")
    fun pairingUrl(appUrl: String, room: String, store: String = "") = "${appUrl.trimEnd('/')}/#pair=$room"

    fun join(room: String, ref: Int) = buildJsonObject {
        put("topic", topic(room)); put("event", "phx_join"); put("ref", ref.toString())
        putJsonObject("payload") {
            putJsonObject("config") {
                putJsonObject("broadcast") { put("self", false); put("ack", false) }
                putJsonObject("presence") { put("key", "") }
                put("private", false)
            }
        }
    }.toString()

    fun heartbeat(ref: Int) = buildJsonObject {
        put("topic", "phoenix"); put("event", "heartbeat"); put("ref", ref.toString()); putJsonObject("payload") {}
    }.toString()

    fun broadcast(room: String, ref: Int, event: String, payload: JsonObject) = buildJsonObject {
        put("topic", topic(room)); put("event", "broadcast"); put("ref", ref.toString())
        putJsonObject("payload") { put("type", "broadcast"); put("event", event); put("payload", payload) }
    }.toString()

    /** The TV's answer to a scan, play or stream request. [product] null = not played here. */
    fun result(id: String, code: String, product: com.processorfreedom.pffireworks.library.Product?, reason: String? = null) = buildJsonObject {
        put("id", id)
        put("code", code)
        put("found", product != null)
        if (product != null) { put("name", product.name); put("brand", product.brand); put("category", product.category) }
        else if (reason != null) put("reason", reason)
    }

    data class Incoming(val event: String, val payload: JsonObject)

    /** Extracts an app-level broadcast from a raw Phoenix frame, or null for protocol chatter. */
    fun parse(frame: String): Incoming? = runCatching {
        val root = kotlinx.serialization.json.Json.parseToJsonElement(frame).jsonObject
        if (root["event"]?.jsonPrimitive?.contentOrNull != "broadcast") return null
        val outer = root["payload"]?.jsonObject ?: return null
        Incoming(outer["event"]?.jsonPrimitive?.contentOrNull ?: return null, outer["payload"]?.jsonObject ?: JsonObject(emptyMap()))
    }.getOrNull()

    fun JsonObject.string(key: String): String? = (this[key] as? JsonPrimitive)?.contentOrNull
}
