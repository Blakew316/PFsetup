sub init()
    m.top.functionName = "go"
end sub

sub go()
    base = "https://huwcrbkplpudpsfczbyg.supabase.co/functions/v1/"
    if m.top.mode = "check"
        m.top.result = postJson(base + "pf-device", { token: m.top.token })
    else
        label = CreateObject("roDeviceInfo").GetModelDisplayName()
        m.top.result = postJson(base + "pf-activate", { code: m.top.code, platform: "roku", label: label })
    end if
end sub

' The body is read even on 4xx, so the server's error text can be shown.
function postJson(url as String, body as Object) as Object
    port = CreateObject("roMessagePort")
    t = CreateObject("roUrlTransfer")
    t.SetUrl(url)
    t.SetCertificatesFile("common:/certs/ca-bundle.crt")
    t.InitClientCertificates()
    t.AddHeader("Content-Type", "application/json")
    t.RetainBodyOnError(true)
    t.SetMessagePort(port)
    if not t.AsyncPostFromString(FormatJson(body)) then return { status: 0, data: {} }
    msg = wait(20000, port)
    if type(msg) <> "roUrlEvent"
        t.AsyncCancel()
        return { status: 0, data: {} }
    end if
    data = invalid
    text = msg.GetString()
    if text <> invalid and text <> "" then data = ParseJson(text)
    if type(data) <> "roAssociativeArray" then data = {}
    return { status: msg.GetResponseCode(), data: data }
end function
