sub init()
    m.idleGroup = m.top.findNode("idle")
    m.idleVideo = m.top.findNode("idleVideo")
    m.welcome = m.top.findNode("welcome")
    m.noDrive = m.top.findNode("noDrive")
    m.storeName = m.top.findNode("storeName")
    m.qr = m.top.findNode("qr")
    m.demo = m.top.findNode("demo")
    m.details = m.top.findNode("details")
    m.pairPanel = m.top.findNode("pairPanel")
    m.notice = m.top.findNode("notice")
    m.noticeText = m.top.findNode("noticeText")
    m.detailsTimer = m.top.findNode("detailsTimer")
    m.noticeTimer = m.top.findNode("noticeTimer")
    m.detailsTimer.observeField("fire", "onDetailsTimer")
    m.noticeTimer.observeField("fire", "onNoticeTimer")
    m.top.findNode("helloTimer").observeField("fire", "sendHello")
    m.demo.observeField("state", "onDemoState")

    m.reg = CreateObject("roRegistrySection", "pf")
    m.room = loadRoom()
    m.paired = m.reg.Read("paired") = "1"
    m.links = ParseJson(m.reg.Read("links"))
    if type(m.links) <> "roAssociativeArray" then m.links = {}
    qrBase = "https://huwcrbkplpudpsfczbyg.supabase.co/functions/v1/pf-pairing-qr?room=" + m.room
    m.qr.uri = qrBase + "&size=384"
    m.top.findNode("bigQr").uri = qrBase + "&size=1024"
    m.qr.visible = true ' always on screen: any phone, any time, one scan

    m.library = invalid
    m.byKey = {}
    m.byVideo = {}
    m.playing = false
    m.idleUrl = ""

    m.libraryTask = CreateObject("roSGNode", "LibraryTask")
    m.libraryTask.observeField("library", "onLibrary")
    m.libraryTask.control = "run"

    m.relay = CreateObject("roSGNode", "RelayTask")
    m.relay.room = m.room
    m.relay.observeField("message", "onPhoneMessage")
    m.relay.control = "run"

    playIdle("")
    showIdle()
    m.top.setFocus(true)
end sub

' ---------- drive ----------

sub onLibrary()
    lib = m.libraryTask.library
    m.byKey = {}
    m.byVideo = {}
    if lib.found
        m.library = lib
        for each p in lib.products
            m.byVideo[LCase(p.rel)] = p
            for each c in p.codes
                k = pfMatchKey(c)
                if k <> "" and not m.byKey.DoesExist(k) then m.byKey[k] = p
            end for
        end for
        m.storeName.text = lib.store
        playIdle(lib.idle)
    else
        m.library = invalid
        m.storeName.text = ""
    end if
    if not m.playing then showIdle()
    sendHello()
end sub

' ---------- scans ----------

sub onEcpScan()
    handleScan(m.top.ecpScan, invalid)
end sub

sub onPhoneMessage()
    msg = m.relay.message
    if msg = invalid or msg.event = invalid then return
    markPaired()
    payload = msg.payload
    if type(payload) <> "roAssociativeArray" then payload = {}
    if msg.event = "ping"
        sendHello()
    else if msg.event = "scan" and payload.code <> invalid
        ' payload.fallback: the shared catalogue's demo, played at once if this drive doesn't have the product
        code = payload.code.toStr().trim()
        if code <> "" and Len(code) <= 64 and findProduct(code) = invalid and type(payload.fallback) = "roAssociativeArray" and payload.fallback.video <> invalid
            fb = payload.fallback
            fb.id = payload.id
            streamDemo(fb)
        else
            handleScan(payload.code.toStr(), payload.id)
        end if
    else if msg.event = "link" and payload.code <> invalid and payload.video <> invalid
        ' staff matched an unknown barcode to a product on the phone: remember it and play it
        if m.byVideo.DoesExist(LCase(payload.video.toStr()))
            k = pfMatchKey(payload.code)
            if k <> ""
                m.links[k] = payload.video.toStr()
                m.reg.Write("links", FormatJson(m.links))
                m.reg.Flush()
            end if
        end if
        handleScan(payload.code.toStr(), payload.id)
    else if msg.event = "play" and payload.video <> invalid
        ' the phone read a box's name (no barcode) and picked the product: play its video
        p = invalid
        rel = LCase(payload.video.toStr())
        if m.byVideo.DoesExist(rel) then p = m.byVideo[rel]
        respond(p, payload.video.toStr(), payload.id)
    else if msg.event = "stream" and payload.video <> invalid
        ' a demo from the shared catalogue (not on this drive): play it if it's a plain video file
        streamDemo(payload)
    else if msg.event = "list"
        sendProducts()
    end if
end sub

sub handleScan(code as String, replyTo as Dynamic)
    code = code.trim()
    if code = "" or Len(code) > 64 then return
    respond(findProduct(code), code, replyTo)
end sub

sub respond(p as Dynamic, code as String, replyTo as Dynamic)
    if replyTo <> invalid
        result = { id: replyTo.toStr(), code: code, found: p <> invalid }
        if m.library = invalid then result.reason = "no-drive"
        if p <> invalid
            result.name = p.name
            result.brand = p.brand
            result.category = p.category
        end if
        send("result", result)
    end if
    if m.library = invalid
        showNotice("Plug in the PF Fireworks drive")
    else if p = invalid
        showNotice("Not on this drive  ·  " + code)
    else
        play(p)
    end if
end sub

' Roku plays video files (mp4 / HLS / mkv) but not YouTube or Vimeo pages: for those it says so at
' once and the phone offers the video itself.
sub streamDemo(payload as Object)
    url = payload.video.toStr()
    direct = CreateObject("roRegex", "^https?://[^\s]+\.(mp4|m4v|mov|m3u8|mkv)(\?[^\s]*)?$", "i")
    ok = payload.kind <> invalid and payload.kind.toStr() = "url" and Len(url) <= 512 and direct.isMatch(url)
    if payload.id <> invalid
        result = { id: payload.id.toStr(), code: url, found: ok }
        if ok
            if payload.name <> invalid then result.name = Left(payload.name.toStr(), 120)
            if payload.brand <> invalid then result.brand = Left(payload.brand.toStr(), 60)
            if payload.category <> invalid then result.category = Left(payload.category.toStr(), 60)
        else
            result.reason = "cant-stream"
        end if
        send("result", result)
    end if
    if not ok then return
    p = { url: url, rel: "", name: "", brand: "", category: "", facts: "", price: "" }
    if payload.name <> invalid then p.name = Left(payload.name.toStr(), 120)
    if payload.brand <> invalid then p.brand = Left(payload.brand.toStr(), 60)
    if payload.category <> invalid then p.category = Left(payload.category.toStr(), 60)
    play(p)
end sub

function findProduct(code as String) as Dynamic
    k = pfMatchKey(code)
    if k = "" then return invalid
    if m.byKey.DoesExist(k) then return m.byKey[k]
    if m.links.DoesExist(k)
        rel = LCase(m.links[k])
        if m.byVideo.DoesExist(rel) then return m.byVideo[rel]
    end if
    return invalid
end function

' ---------- playback ----------

sub play(p as Object)
    m.playing = true
    m.pairPanel.visible = false
    m.notice.visible = false
    m.idleVideo.control = "stop" ' frees the decoder for the demo
    m.idleGroup.visible = false

    content = CreateObject("roSGNode", "ContentNode")
    content.url = p.url
    content.title = p.name
    path = LCase(p.url)
    if Instr(1, path, "?") > 0 then path = Left(path, Instr(1, path, "?") - 1)
    if Right(path, 4) = ".mkv"
        content.streamFormat = "mkv"
    else if Right(path, 5) = ".m3u8"
        content.streamFormat = "hls"
    else
        content.streamFormat = "mp4"
    end if
    m.demo.content = content
    m.demo.visible = true
    m.demo.control = "play"

    eyebrow = []
    if p.category <> "" then eyebrow.push(UCase(p.category))
    if p.brand <> "" then eyebrow.push(UCase(p.brand))
    m.top.findNode("eyebrow").text = eyebrow.join("   ·   ")
    m.top.findNode("title").text = p.name
    m.top.findNode("facts").text = p.facts
    m.top.findNode("price").text = p.price
    m.top.findNode("priceCaption").visible = p.price <> ""
    m.details.visible = true
    m.detailsTimer.control = "start"
end sub

sub onDemoState()
    state = m.demo.state
    if state = "finished"
        stopDemo()
    else if state = "error"
        name = m.top.findNode("title").text
        stopDemo()
        showNotice("Couldn't play " + name)
    end if
end sub

sub stopDemo()
    m.playing = false
    m.demo.control = "stop"
    m.demo.visible = false
    m.details.visible = false
    m.idleGroup.visible = true
    m.idleVideo.control = "play"
    showIdle()
end sub

sub onDetailsTimer()
    m.details.visible = false ' let the fireworks have the screen
end sub

' ---------- idle screen ----------

sub playIdle(driveFile as String)
    url = driveFile
    if url = "" then url = "https://blakew316.github.io/PFsetup/media/hero.mp4"
    if m.idleUrl = url then return
    m.idleUrl = url
    content = CreateObject("roSGNode", "ContentNode")
    content.url = url
    content.streamFormat = "mp4"
    m.idleVideo.content = content
    if not m.playing then m.idleVideo.control = "play"
end sub

sub showIdle()
    hasDrive = m.library <> invalid
    m.welcome.visible = hasDrive
    m.noDrive.visible = not hasDrive
    m.qr.visible = true
end sub

sub showNotice(text as String)
    m.noticeText.text = text
    m.notice.visible = true
    m.noticeTimer.control = "stop"
    m.noticeTimer.control = "start"
end sub

sub onNoticeTimer()
    m.notice.visible = false
end sub

' ---------- phone ----------

function loadRoom() as String
    room = m.reg.Read("room")
    if CreateObject("roRegex", "^[0-9a-f]{32}$", "").isMatch(room) then return room
    room = LCase(CreateObject("roRegex", "-", "").replaceAll(CreateObject("roDeviceInfo").GetRandomUUID(), ""))
    m.reg.Write("room", room)
    m.reg.Flush()
    return room
end function

sub markPaired()
    if m.paired then return
    m.paired = true
    m.reg.Write("paired", "1")
    m.reg.Flush()
    m.pairPanel.visible = false
end sub

sub send(event as String, payload as Object)
    m.relay.outbox = { event: event, payload: payload }
end sub

sub sendHello()
    count = 0
    storeName = "Store TV"
    if m.library <> invalid
        count = m.library.products.count()
        if m.library.store <> "" then storeName = m.library.store
    end if
    send("hello", { store: storeName, demos: count })
end sub

' The drive's products, in pages (broadcast messages are size-limited).
sub sendProducts()
    items = []
    if m.library <> invalid then items = m.library.products
    pages = Int((items.count() + 199) / 200)
    if pages = 0 then pages = 1
    for page = 0 to pages - 1
        chunk = []
        for i = page * 200 to page * 200 + 199
            if i >= items.count() then exit for
            p = items[i]
            chunk.push({ v: p.rel, n: p.name, b: p.brand, c: p.category })
        end for
        send("products", { page: page, pages: pages, items: chunk })
    end for
end sub

' ---------- remote ----------

function onKeyEvent(key as String, press as Boolean) as Boolean
    if not press then return false
    if m.playing
        if key = "back"
            stopDemo()
            return true
        else if key = "OK"
            m.details.visible = not m.details.visible
            return true
        end if
        return false
    end if
    if m.pairPanel.visible
        if key = "back" or key = "OK"
            m.pairPanel.visible = false
            return true
        end if
        return false
    end if
    if key = "OK" or key = "options"
        m.pairPanel.visible = true ' a big code for pairing (another) phone
        return true
    end if
    return false
end function
