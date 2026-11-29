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

    @Test fun pagesAndUnsafeValuesAreRefused() {
        assertNull(streamProduct("https://vimeo.com/265064876", "url", "Rocket", "", ""))          // a page, not a file
        assertNull(streamProduct("http://dominatorfireworks.com/video/DUSA5497.mp4", "url", "X", "", "")) // cleartext
        assertNull(streamProduct("abc'</script>", "youtube", "X", "", ""))                        // not an id
        assertNull(streamProduct("yhYbbpRgdfw", "url", "X", "", ""))
    }

    @Test fun missingNameStillShowsSomething() {
        assertEquals("Demo", streamProduct("yhYbbpRgdfw", "youtube", " ", "", "")!!.name)
    }
}
