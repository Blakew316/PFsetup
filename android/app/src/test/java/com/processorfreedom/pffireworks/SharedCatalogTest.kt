package com.processorfreedom.pffireworks

import com.processorfreedom.pffireworks.library.CatalogSync
import com.processorfreedom.pffireworks.library.SharedCatalog
import com.processorfreedom.pffireworks.pairing.PairingProtocol
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.OkHttpClient
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test
import java.nio.file.Files

/** Scans without a drive: the shared catalogue the TV downloads itself. */
class SharedCatalogTest {
    private val text = """
        {"format":1,"synced_at":"2026-11-30T01:31:32.868Z",
         "products":[["Light Brigade","Brothers","500 Gram","BP2453","yhYbbpRgdfw","youtube"],
                     ["Celebrate America","Dominator","","DUSA5497","https://dominatorfireworks.com/video/DUSA5497.mp4","url"],
                     ["No Video Yet","","","","",""],
                     ["Short Row"]],
         "codes":{"71234567890":0,"BP2453":0,"DUSA5497":1,"555":2,"999":3,"404":42}}
    """.trimIndent()

    @Test fun scannedCodesMatchByMatchKey() {
        val catalog = SharedCatalog.parse(text)!!
        assertEquals(4, catalog.size)
        assertEquals("Light Brigade", catalog.find("0071234567890")!!.name) // EAN-13 scan of the UPC
        assertEquals("Light Brigade", catalog.find("bp-2453")!!.name)
        assertEquals("youtube", catalog.find("BP2453")!!.kind)
        assertEquals("https://dominatorfireworks.com/video/DUSA5497.mp4", catalog.find("DUSA5497")!!.video)
        assertEquals("", catalog.find("999")!!.brand) // short rows read as blanks
        assertNull(catalog.find("12345"))
        assertNull(catalog.find("404")) // points past the product list
        assertNull(catalog.find(""))
    }

    @Test fun catalogueVideosPlayThroughTheStreamingPath() {
        val catalog = SharedCatalog.parse(text)!!
        val entry = catalog.find("71234567890")!!
        assertEquals("yhYbbpRgdfw", streamProduct(entry.video, entry.kind, entry.name, entry.brand, entry.category)!!.youtube)
        val none = catalog.find("555")!!
        assertNull(streamProduct(none.video, none.kind, none.name, none.brand, none.category))
    }

    @Test fun damagedOrNewerFilesAreIgnored() {
        assertNull(SharedCatalog.parse("{\"format\":2,\"products\":[],\"codes\":{}}"))
        assertNull(SharedCatalog.parse("<html>"))
        assertNull(SharedCatalog.parse(text.take(100)))
    }

    @Test fun savedCopyIsReadAtStart() {
        val dir = Files.createTempDirectory("pf-cat").toFile()
        val sync = CatalogSync(dir, "https://example.invalid/catalog.json", OkHttpClient())
        assertNull(sync.cached())
        dir.resolve("shared-catalog.json").writeText(text)
        assertEquals("Light Brigade", sync.cached()!!.find("BP2453")!!.name)
        dir.deleteRecursively()
    }

    @Test fun replyToThePhoneKeepsTheSameFormat() {
        val product = streamProduct("yhYbbpRgdfw", "youtube", "Light Brigade", "Brothers", "500 Gram")
        val found = PairingProtocol.result("t1", "BP2453", product)
        assertEquals("t1", found["id"]!!.jsonPrimitive.content)
        assertEquals("BP2453", found["code"]!!.jsonPrimitive.content)
        assertEquals("true", found["found"]!!.jsonPrimitive.content)
        assertEquals("Light Brigade", found["name"]!!.jsonPrimitive.content)
        assertEquals("Brothers", found["brand"]!!.jsonPrimitive.content)
        assertEquals("500 Gram", found["category"]!!.jsonPrimitive.content)
        assertNull(found["reason"])

        val cant = PairingProtocol.result("t2", "X", null, reason = "cant-stream")
        assertEquals("false", cant["found"]!!.jsonPrimitive.content)
        assertEquals("cant-stream", cant["reason"]!!.jsonPrimitive.content)
        assertFalse(cant.containsKey("name"))

        val missing = PairingProtocol.result("t3", "X", null)
        assertNull(missing["reason"]) // never "no-drive": the phone would ask for a drive
        assertNotNull(missing["code"])
    }
}
