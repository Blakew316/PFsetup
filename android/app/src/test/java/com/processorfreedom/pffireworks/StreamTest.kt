package com.processorfreedom.pffireworks

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Which shared-catalogue demos the TV plays itself, and which it hands back to the phone. */
class StreamTest {
    @Test fun youtubeIdPlaysInTheEmbeddedPlayer() {
        val p = streamProduct("yhYbbpRgdfw", "youtube", "#10 Gold Sparkler", "Black Cat", "Sparkler")!!
        assertEquals("yhYbbpRgdfw", p.youtube)
        assertEquals("", p.stream)
        assertEquals("#10 Gold Sparkler", p.name)
    }

    @Test fun httpsVideoFilePlaysInThePlayer() {
        val p = streamProduct("https://dominatorfireworks.com/video/DUSA5497.mp4", "url", "Celebrate America", "", "")!!
        assertEquals("https://dominatorfireworks.com/video/DUSA5497.mp4", p.stream)
        assertEquals("https://www.dropbox.com/s/a/x.mp4?raw=1", streamProduct("https://www.dropbox.com/s/a/x.mp4?raw=1", "url", "X", "", "")!!.stream)
    }

    @Test fun vimeoAndWistiaPlayInTheirOwnPlayers() {
        assertEquals("https://player.vimeo.com/video/265064876?autoplay=1", streamProduct("https://vimeo.com/265064876", "url", "Rocket", "", "")!!.embed)
        assertEquals("https://player.vimeo.com/video/265064876?autoplay=1&h=a1b2c3d4e5",
            streamProduct("https://vimeo.com/265064876/a1b2c3d4e5", "url", "Rocket", "", "")!!.embed) // unlisted
        assertEquals("https://player.vimeo.com/video/42?autoplay=1", streamProduct("https://player.vimeo.com/video/42", "url", "X", "", "")!!.embed)
        assertEquals("https://fast.wistia.net/embed/iframe/5tc37i1wqs?autoPlay=true",
            streamProduct("https://jakesfireworks.wistia.com/medias/5tc37i1wqs", "url", "X", "", "")!!.embed)
        assertEquals("https://fast.wistia.net/embed/iframe/wc623n339u?autoPlay=true",
            streamProduct("https://fast.wistia.com/embed/iframe/wc623n339u?autoplay=0", "url", "X", "", "")!!.embed)
        assertEquals("", streamProduct("https://vimeo.com/1", "url", "X", "", "")!!.stream)
    }

    @Test fun pagesAndUnsafeValuesAreRefused() {
        assertNull(streamProduct("https://example.com/demo-page", "url", "Rocket", "", ""))         // a page, not a file
        assertNull(streamProduct("https://jakesfireworks.wistia.com/s/7vblieyceop", "url", "X", "", "")) // share page, no id
        assertNull(streamProduct("https://vimeo.com/123\"><script>", "url", "X", "", ""))
        assertNull(streamProduct("http://dominatorfireworks.com/video/DUSA5497.mp4", "url", "X", "", "")) // cleartext
        assertNull(streamProduct("abc'</script>", "youtube", "X", "", ""))                        // not an id
        assertNull(streamProduct("yhYbbpRgdfw", "url", "X", "", ""))
    }

    @Test fun missingNameStillShowsSomething() {
        assertEquals("Demo", streamProduct("yhYbbpRgdfw", "youtube", " ", "", "")!!.name)
    }
}
