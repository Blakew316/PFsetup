sub init()
    m.idleGroup = m.top.findNode("idle")
    m.idleVideo = m.top.findNode("idleVideo")
    m.welcome = m.top.findNode("welcome")
    m.storeName = m.top.findNode("storeName")
    m.qr = m.top.findNode("qr")
    m.demo = m.top.findNode("demo")
    m.details = m.top.findNode("details")
    m.pairPanel = m.top.findNode("pairPanel")
    m.notice = m.top.findNode("notice")
    m.noticeText = m.top.findNode("noticeText")
    m.activateGroup = m.top.findNode("activate")
    m.actPrompt = m.top.findNode("actPrompt")
    m.actStatus = m.top.findNode("actStatus")
    m.detailsTimer = m.top.findNode("detailsTimer")
    m.noticeTimer = m.top.findNode("noticeTimer")
    m.helloTimer = m.top.findNode("helloTimer")
    m.checkTimer = m.top.findNode("checkTimer")
    m.detailsTimer.observeField("fire", "onDetailsTimer")
    m.noticeTimer.observeField("fire", "onNoticeTimer")
    m.helloTimer.observeField("fire", "sendHello")
    m.checkTimer.observeField("fire", "checkDevice")
    m.demo.observeField("state", "onDemoState")

    m.reg = CreateObject("roRegistrySection", "pf")
    m.room = loadRoom()
    m.paired = m.reg.Read("paired") = "1"
    m.links = ParseJson(m.reg.Read("links"))
    if type(m.links) <> "roAssociativeArray" then m.links = {}

    m.library = invalid
    m.byKey = {}
    m.byVideo = {}
    m.playing = false
    m.idleUrl = ""
    m.libraryTask = invalid
    m.relay = invalid
    m.qrReady = false

    ' activation state
    m.active = false
    m.pad = invalid
    m.legacyPad = false
    m.busy = false
    m.actMessage = ""
    m.checkTask = invalid
    m.actTask = invalid
    m.token = m.reg.Read("token")
    m.store = m.reg.Read("store")

    if isToken(m.token)
        startApp()
    else
        m.token = ""
        showActivation("")
    end if
end sub

' ---------- activation ----------

' The activation screen. Nothing else runs behind it: no pairing code, no relay, no drive scan.
sub showActivation(message as String)
    m.active = false
    m.busy = false
    m.actMessage = message
    m.actStatus.text = message
    m.activateGroup.visible = true
    openPad()
end sub

' Roku's own PIN pad (remote and voice entry, Roku OS 10+); the legacy PinDialog on older firmware.
sub openPad()
    if m.pad <> invalid then return
    pad = CreateObject("roSGNode", "StandardPinPadDialog")
    if pad <> invalid
        m.legacyPad = false
        pad.textEditBox.maxTextLength = 6
        pad.textEditBox.secureMode = false
        pad.observeField("pin", "onPadPin")
    else
        pad = CreateObject("roSGNode", "PinDialog")
        if pad = invalid then return
        m.legacyPad = true
        pad.pinPad.pinLength = 6
        pad.pinPad.secureMode = false
        pad.pinPad.observeField("pin", "onPadPin")
    end if
    pad.title = "Activate PF Fireworks"
    pad.buttons = ["Activate"]
    pad.observeField("buttonSelected", "onPadButton")
    pad.observeField("wasClosed", "onPadClosed")
    m.pad = pad
    setPadMessage(m.actMessage)
    m.actPrompt.visible = false
    m.top.dialog = pad
end sub

sub closePad()
    if m.pad = invalid then return
    pad = m.pad
    m.pad = invalid
    if m.legacyPad then pad.pinPad.unobserveField("pin") else pad.unobserveField("pin")
    pad.unobserveField("buttonSelected")
    pad.unobserveField("wasClosed")
    pad.close = true
    m.actPrompt.visible = true
end sub

sub setPadMessage(extra as String)
    if m.pad = invalid then return
    lines = ["Enter the 6-digit code from your email."]
    if extra <> "" then lines.push(extra)
    if m.legacyPad
        m.pad.message = lines.join(Chr(10))
    else
        m.pad.message = lines
    end if
end sub

function padPin() as String
    if m.pad = invalid then return ""
    pin = invalid
    if m.legacyPad then pin = m.pad.pinPad.pin else pin = m.pad.pin
    if pin = invalid then return ""
    return pin.toStr().trim()
end function

sub onPadPin()
    if m.busy then return
    pin = padPin()
    if Len(pin) = 6 then submitCode(pin) ' the sixth digit sends it
end sub

sub onPadButton()
    if m.busy then return
    pin = padPin()
    if Len(pin) <> 6
        setPadMessage("The code is 6 digits.")
        return
    end if
    submitCode(pin)
end sub

' Back (or Options) closed the pad: the screen behind says how to get it back; Back again exits.
sub onPadClosed()
    if m.pad = invalid then return
    pad = m.pad
    m.pad = invalid
    if m.legacyPad then pad.pinPad.unobserveField("pin") else pad.unobserveField("pin")
    pad.unobserveField("buttonSelected")
    pad.unobserveField("wasClosed")
    m.actPrompt.visible = true
    m.top.setFocus(true)
end sub

sub submitCode(code as String)
    if m.busy then return
    if not CreateObject("roRegex", "^[0-9]{6}$", "").isMatch(code)
        setPadMessage("The code is 6 digits.")
        return
    end if
    m.busy = true
    m.actStatus.text = "Activating…"
    setPadMessage("Activating…")
    task = CreateObject("roSGNode", "ActivationTask")
    task.mode = "activate"
    task.code = code
    task.observeField("result", "onActivated")
    task.control = "run"
    m.actTask = task ' keep it alive until it answers
end sub

sub onActivated(event as Object)
    r = event.getData()
    m.actTask = invalid
    m.busy = false
    if m.active then return
    status = 0
    data = {}
    if type(r) = "roAssociativeArray"
        if r.status <> invalid then status = r.status
        if type(r.data) = "roAssociativeArray" then data = r.data
    end if
    if status = 200 and isToken(data.token)
        m.token = data.token.toStr()
        m.store = ""
        if isText(data.store) then m.store = Left(data.store.toStr().trim(), 80)
        m.reg.Write("token", m.token)
        m.reg.Write("store", m.store)
        m.reg.Flush()
        startApp()
        return
    end if
    if status <= 0
        message = "No internet connection. Check the TV's network and try again."
    else if isText(data.error) and data.error.toStr().trim() <> ""
        message = Left(data.error.toStr().trim(), 160)
    else
        message = "That didn't work. Try again."
    end if
    ' a fresh pad (empty) with the server's message, ready for another try
    m.actMessage = message
    m.actStatus.text = message
    if m.pad <> invalid
        closePad()
        openPad()
    end if
end sub

' The check-in, when the app starts and every 5 minutes (checkTimer); it also shows the TV as online on
' the admin page. Still allowed? A switched-off TV goes back to the activation screen; no answer keeps it running.
sub checkDevice()
    if m.token = "" or m.checkTask <> invalid then return
    task = CreateObject("roSGNode", "ActivationTask")
    task.mode = "check"
    task.token = m.token
    task.observeField("result", "onChecked")
    task.control = "run"
    m.checkTask = task
end sub

' Only 200 {active: false} switches the TV off; 200 {active: true, store} keeps it running under the store's
' current name. Anything else (no internet, a timeout, another status, an odd reply) changes nothing.
sub onChecked(event as Object)
    r = event.getData()
    task = event.getRoSGNode()
    m.checkTask = invalid
    if m.token = "" or task = invalid or task.token <> m.token then return
    if type(r) <> "roAssociativeArray" or r.status = invalid or type(r.data) <> "roAssociativeArray" then return
    if r.status <> 200 or not isBool(r.data.active) then return
    if r.data.active = false
        deactivate()
    else if isText(r.data.store)
        storeName = Left(r.data.store.toStr().trim(), 80)
        if storeName <> "" and storeName <> m.store
            m.store = storeName
            m.reg.Write("store", m.store)
            m.reg.Flush()
            m.storeName.text = m.store
            sendHello()
        end if
    end if
end sub

sub deactivate()
    m.token = ""
    m.store = ""
    m.reg.Delete("token")
    m.reg.Delete("store")
    ' Forget the phone pairing too: a phone paired before must not control this TV once it is
    ' activated again (possibly for another store). A new room means a new pairing code.
    m.reg.Delete("room")
    m.reg.Delete("paired")
    m.reg.Delete("links")
    m.reg.Flush()
    m.room = loadRoom()
    m.paired = false
    m.links = {}
    m.qrReady = false
    m.helloTimer.control = "stop"
    m.checkTimer.control = "stop"
    stopTasks()
    m.playing = false
    m.demo.control = "stop"
    m.demo.visible = false
    m.details.visible = false
    m.detailsTimer.control = "stop"
    m.idleVideo.control = "stop"
    m.idleUrl = ""
    m.idleGroup.visible = false
    m.pairPanel.visible = false
    m.notice.visible = false
    m.storeName.text = ""
    showActivation("This TV was switched off. Enter a new code to use it again.")
end sub

function isToken(value as Dynamic) as Boolean
    if not isText(value) then return false
    return CreateObject("roRegex", "^[0-9a-f]{64}$", "").isMatch(value.toStr())
end function

function isText(value as Dynamic) as Boolean
    t = type(value)
    return t = "roString" or t = "String"
end function

function isBool(value as Dynamic) as Boolean
    t = type(value)
    return t = "roBoolean" or t = "Boolean"
end function

' ---------- the app (activated) ----------

sub startApp()
    m.active = true
    closePad()
    m.activateGroup.visible = false
    m.storeName.text = m.store
    if not m.qrReady
        m.qrReady = true
        qrBase = "https://huwcrbkplpudpsfczbyg.supabase.co/functions/v1/pf-pairing-qr?room=" + m.room
        m.qr.uri = qrBase + "&size=384"
        m.top.findNode("bigQr").uri = qrBase + "&size=1024"
    end if
    m.idleGroup.visible = true
    startTasks()
    playIdle("")
    showIdle()
    m.helloTimer.control = "start"
    m.checkTimer.control = "start"
    checkDevice() ' at once too, so a TV just switched on or activated shows as online straight away
    m.top.setFocus(true)
end sub

sub startTasks()
    if m.libraryTask = invalid
        m.libraryTask = CreateObject("roSGNode", "LibraryTask")
        m.libraryTask.observeField("library", "onLibrary")
        m.libraryTask.control = "run"
    end if
    if m.relay = invalid
        m.relay = CreateObject("roSGNode", "RelayTask")
        m.relay.room = m.room
        m.relay.observeField("message", "onPhoneMessage")
        m.relay.control = "run"
    end if
end sub

sub stopTasks()
    if m.relay <> invalid
        m.relay.unobserveField("message")
        m.relay.quit = true
        m.relay.control = "stop"
        m.relay = invalid
    end if
    if m.libraryTask <> invalid
        m.libraryTask.unobserveField("library")
        m.libraryTask.quit = true
        m.libraryTask.control = "stop"
        m.libraryTask = invalid
    end if
    m.library = invalid
    m.byKey = {}
    m.byVideo = {}
end sub

' ---------- drive (optional: its files play first when it has the product) ----------

sub onLibrary()
    if m.libraryTask = invalid then return
    lib = m.libraryTask.library
    m.byKey = {}
    m.byVideo = {}
    if type(lib) = "roAssociativeArray" and lib.found = true
        m.library = lib
        for each p in lib.products
            m.byVideo[LCase(p.rel)] = p
            for each c in p.codes
                k = pfMatchKey(c)
                if k <> "" and not m.byKey.DoesExist(k) then m.byKey[k] = p
            end for
        end for
        playIdle(lib.idle)
    else
        m.library = invalid
        playIdle("")
    end if
    if not m.playing then showIdle()
    sendHello()
end sub

' ---------- scans ----------

sub onEcpScan()
    if not m.active then return
    handleScan(m.top.ecpScan, invalid)
end sub

sub onPhoneMessage()
    if not m.active or m.relay = invalid then return
    msg = m.relay.message
    if msg = invalid or msg.event = invalid then return
    markPaired()
    payload = msg.payload
    if type(payload) <> "roAssociativeArray" then payload = {}
    if msg.event = "ping"
        sendHello()
    else if msg.event = "scan" and payload.code <> invalid
        ' payload.fallback: the shared catalogue's demo, played at once when there's no drive or the
        ' drive doesn't have the product
        code = payload.code.toStr().trim()
        if code <> "" and Len(code) <= 64 and findProduct(code) = invalid and type(payload.fallback) = "roAssociativeArray" and payload.fallback.video <> invalid
            fb = payload.fallback
            fb.id = payload.id
            fb.code = code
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
        ' a demo from the shared catalogue (not on a drive): play it if it's a plain video file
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

' A product from the drive, or invalid (no drive, or not on it, and no catalogue demo came with the scan).
sub respond(p as Dynamic, code as String, replyTo as Dynamic)
    if replyTo <> invalid
        result = { id: replyTo.toStr(), code: code, found: p <> invalid }
        if p <> invalid
            result.name = p.name
            result.brand = p.brand
            result.category = p.category
        end if
        send("result", result)
    end if
    if p = invalid
        showNotice("Not in the catalogue · " + code)
    else
        play(p)
    end if
end sub

' Roku plays video files (mp4 / HLS / mkv) but not YouTube or Vimeo pages: for those it says so at
' once and the phone offers the video itself.
sub streamDemo(payload as Object)
    url = payload.video.toStr()
    code = url
    if payload.code <> invalid then code = payload.code.toStr()
    direct = CreateObject("roRegex", "^https?://[^\s]+\.(mp4|m4v|mov|m3u8|mkv)(\?[^\s]*)?$", "i")
    ok = payload.kind <> invalid and payload.kind.toStr() = "url" and Len(url) <= 512 and direct.isMatch(url)
    name = ""
    if payload.name <> invalid then name = Left(payload.name.toStr(), 120)
    if payload.id <> invalid
        result = { id: payload.id.toStr(), code: code, found: ok }
        if ok
            result.name = name
            if payload.brand <> invalid then result.brand = Left(payload.brand.toStr(), 60)
            if payload.category <> invalid then result.category = Left(payload.category.toStr(), 60)
        else
            result.reason = "cant-stream"
        end if
        send("result", result)
    end if
    if not ok
        if name <> "" then showNotice(name + " · the demo will play on the phone")
        return
    end if
    p = { url: url, rel: "", name: name, brand: "", category: "", facts: "", price: "" }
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
    ' https demos (most are now) validate against Roku's own certificate bundle on every firmware
    content.HttpCertificatesFile = "common:/certs/ca-bundle.crt"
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
    if not m.playing then return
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
    if m.active and not m.playing then m.idleVideo.control = "play"
end sub

' The same welcome whether or not a drive is plugged in.
sub showIdle()
    m.welcome.visible = true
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
    if m.relay = invalid then return
    m.relay.outbox = { event: event, payload: payload }
end sub

' The store's name comes from activation; the demo count from the drive, if there is one.
sub sendHello()
    if not m.active then return
    count = 0
    if m.library <> invalid then count = m.library.products.count()
    storeName = m.store
    if storeName = "" then storeName = "Store TV"
    send("hello", { store: storeName, demos: count })
end sub

' The drive's products, in pages (broadcast messages are size-limited). No drive: one empty page.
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
    if not m.active
        ' activation screen: OK brings the PIN pad back; Back (unhandled) leaves the channel
        if m.pad <> invalid then return key = "back"
        if key = "OK"
            openPad()
            return true
        end if
        return false
    end if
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
