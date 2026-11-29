package com.processorfreedom.pffireworks

import com.processorfreedom.pffireworks.library.Barcode
import com.processorfreedom.pffireworks.library.CatalogParser
import com.processorfreedom.pffireworks.library.FileNames
import com.processorfreedom.pffireworks.library.LibraryIndex
import com.processorfreedom.pffireworks.scan.ScanBuffer
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class BarcodeTest {
    @Test
    fun sharedVectorsMatchTheDriveBuilder() {
        val dir = System.getProperty("pf.specDir") ?: "../../spec"
        val vectors = Json.parseToJsonElement(File(dir, "barcode-vectors.json").readText())
            .jsonObject.getValue("vectors").jsonArray
        assertTrue(vectors.size > 5)
        vectors.forEach { v ->
            val o = v.jsonObject
            assertEquals(o.getValue("why").jsonPrimitive.content,
                o.getValue("key").jsonPrimitive.content, Barcode.matchKey(o.getValue("input").jsonPrimitive.content))
        }
    }
}

class FileNamesTest {
    @Test
    fun parsesCodesAndName() {
        val p = FileNames.parse("071234567890+BP2453__Light Brigade.mp4")!!
        assertEquals(listOf("071234567890", "BP2453"), p.codes)
        assertEquals("Light Brigade", p.name)
    }

    @Test
    fun bareNumbersWorkButWordsAndPartialsDoNot() {
        assertEquals(listOf("071234567890"), FileNames.parse("071234567890.mp4")!!.codes)
        assertNull(FileNames.parse("Finale.mp4"))
        assertNull(FileNames.parse("BP2453__Light Brigade.mp4.part"))
        assertNull(FileNames.parse("BP2453__Light Brigade.part.mp4"))
        assertNull(FileNames.parse("yt-dlp.conf"))
        assertNull(FileNames.parse(".hidden__x.mp4"))
    }
}

class CatalogTest {
    private val json = """
        {"version":1,"store":{"name":"Boom Town","tagline":""},
         "settings":{"muted":true,"showPrice":false,"showcaseAfterSeconds":45,"futureSetting":1},
         "products":[
           {"codes":["071234567890","BP2453"],"name":"Light Brigade","video":"videos/BP2453__Light Brigade.mp4",
            "brand":"Brothers Pyrotechnics","shots":42,"price":"$89.99","effects":["gold","crackle"]},
           {"codes":[],"name":"No Codes","video":"videos/x.mp4"}
         ]}
    """.trimIndent()

    @Test
    fun readsJsonAndToleratesUnknownFields() {
        val c = CatalogParser.parseJson(json)
        assertEquals("Boom Town", c.store.name)
        assertTrue(c.store.tagline.isNotBlank())
        assertTrue(c.settings.muted)
        assertEquals(45, c.settings.showcaseAfterSeconds)
        assertEquals(1, c.products.size)
        assertEquals(42, c.products[0].shots)
        assertEquals(setOf("71234567890", "BP2453"), c.products[0].keys)
    }

    @Test
    fun readsHandMadeCsvWithQuotes() {
        val csv = "﻿codes,name,video,shots,effects\r\n" +
            "\"0712, BP2453\",\"Light \"\"Big\"\" Brigade\",videos\\lb.mp4,42 shots,\"gold, red\"\r\n" +
            ",Skipped,videos/x.mp4,,\n"
        val c = CatalogParser.parseCsv(csv)
        assertEquals(1, c.products.size)
        val p = c.products[0]
        assertEquals(listOf("0712", "BP2453"), p.codes)
        assertEquals("Light \"Big\" Brigade", p.name)
        assertEquals("videos/lb.mp4", p.video)
        assertEquals(42, p.shots)
        assertEquals(listOf("gold", "red"), p.effects)
    }
}

class LibraryIndexTest {
    @Test
    fun catalogFirstThenLooseFilesAndCatalogWinsConflicts() {
        val catalog = CatalogParser.parseJson(
            """{"products":[{"codes":["071234567890"],"name":"Dragon Fury","video":"videos/071234567890__Dragon Fury.mp4"},
                            {"codes":["999"],"name":"Gone","video":"videos/999__Gone.mp4"}]}"""
        )
        val index = LibraryIndex.build(catalog, listOf(
            "071234567890__Dragon Fury.mp4",
            "BP2453__Light Brigade.mp4",
            "071234567890__Duplicate.mp4",
            "holiday.mp4",
            "yt-dlp.conf",
        ))
        assertEquals("Dragon Fury", index.find("0071234567890")!!.name) // EAN-13 scan of the UPC
        assertEquals("Light Brigade", index.find("bp-2453")!!.name)
        assertEquals("videos/BP2453__Light Brigade.mp4", index.find("BP2453")!!.video)
        assertNull(index.find("999"))
        assertNull(index.find(""))
        assertEquals(listOf("Dragon Fury", "Light Brigade"), index.products.map { it.name })
        assertTrue(index.warnings.any { "Missing video" in it })
        assertTrue(index.warnings.any { "already used" in it })
    }

    @Test
    fun worksWithNoCatalogAtAll() {
        val index = LibraryIndex.build(null, listOf("P5011__Bump Bear 16s.mp4"))
        assertEquals("Bump Bear 16s", index.find("P5011")!!.name)
        assertEquals("PF Fireworks", index.catalog.store.name)
    }
}

class ScanBufferTest {
    private fun ScanBuffer.type(text: String, start: Long, gap: Long): Long {
        var t = start
        text.forEach { onChar(it, t); t += gap }
        return t
    }

    @Test
    fun fastBurstWithEnterIsAScan() {
        val b = ScanBuffer()
        val end = b.type("071234567890", 1_000, 8)
        assertEquals("071234567890", b.onEnter(end))
        assertTrue(b.isEmpty)
    }

    @Test
    fun slowRemoteKeypressesAreNotAScan() {
        val b = ScanBuffer()
        val end = b.type("1234", 1_000, 600)
        assertNull(b.onEnter(end))
        assertNull(b.onTick(end + 1_000))
    }

    @Test
    fun scannerWithoutEnterCompletesAfterAPause() {
        val b = ScanBuffer()
        val end = b.type("BP2453", 1_000, 10)
        assertNull(b.onTick(end + 100))
        assertEquals("BP2453", b.onTick(end + 400))
    }

    @Test
    fun shortBurstWithoutEnterIsIgnoredButEnterAcceptsIt() {
        val b = ScanBuffer()
        var end = b.type("P50", 1_000, 10)
        assertNull(b.onTick(end + 400))
        end = b.type("P5011", 5_000, 10)
        assertEquals("P5011", b.onEnter(end))
    }

    @Test
    fun aPauseMidwayStartsOver() {
        val b = ScanBuffer()
        b.type("999", 1_000, 10)
        val end = b.type("BP2453", 2_000, 10)
        assertEquals("BP2453", b.onEnter(end))
    }
}
