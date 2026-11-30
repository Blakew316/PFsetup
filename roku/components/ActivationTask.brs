sub init()
    m.top.functionName = "go"
end sub

sub go()
    host = "https://huwcrbkplpudpsfczbyg.supabase.co"
    if m.top.mode = "check"
        ' the check-in: a cheap database call that also marks this TV as seen for the admin page
        key = "sb_publishable_exFUL5voOBa-XERzwFLkqg_DKEydcc3" ' public client key (same as the website)
        m.top.result = postJson(host + "/rest/v1/rpc/pf_device_ping", { p_token: m.top.token }, key)
    else
        label = CreateObject("roDeviceInfo").GetModelDisplayName()
        m.top.result = postJson(host + "/functions/v1/pf-activate", { code: m.top.code, platform: "roku", label: label })
    end if
end sub

' The body is read even on 4xx, so the server's error text can be shown. key: the apikey header, if any.
function postJson(url as String, body as Object, key = "" as String) as Object
    port = CreateObject("roMessagePort")
    t = CreateObject("roUrlTransfer")
    t.SetUrl(url)
    t.SetCertificatesFile("common:/certs/ca-bundle.crt")
    t.InitClientCertificates()
    if key <> "" then t.AddHeader("apikey", key)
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
