sub init()
    m.top.functionName = "talk"
end sub

sub talk()
    base = "https://huwcrbkplpudpsfczbyg.supabase.co"
    key = "sb_publishable_exFUL5voOBa-XERzwFLkqg_DKEydcc3" ' public client key (same as the website)
    port = CreateObject("roMessagePort")
    m.top.observeField("outbox", port)
    m.top.observeField("quit", port) ' set when the TV is switched off: end the thread
    clock = CreateObject("roTimespan")
    after = -1            ' -1: first ask for the current position, so old scans aren't replayed
    poll = invalid
    pollDue = 0
    gap = 800
    sending = {}

    while true
        if poll = invalid and clock.TotalMilliseconds() >= pollDue
            poll = transfer(base + "/rest/v1/rpc/pf_poll", key, port)
            poll.AsyncPostFromString(FormatJson({ p_room: m.top.room, p_after: after }))
        end if

        msg = wait(100, port)
        kind = type(msg)
        if kind = "roUrlEvent"
            id = msg.GetSourceIdentity()
            if poll <> invalid and id = poll.GetIdentity()
                poll = invalid
                if msg.GetResponseCode() = 200
                    m.top.online = true
                    rows = ParseJson(msg.GetString())
                    if type(rows) = "roArray"
                        for each row in rows
                            if row.id <> invalid and row.id > after then after = row.id
                            if type(row.payload) = "roAssociativeArray" then m.top.message = row.payload
                        end for
                    end if
                    gap = 800
                else
                    m.top.online = false
                    gap = gap * 2
                    if gap > 10000 then gap = 10000
                end if
                pollDue = clock.TotalMilliseconds() + gap
            else
                sending.Delete(id.toStr())
            end if
        else if kind = "roSGNodeEvent" and msg.getField() = "quit"
            return
        else if kind = "roSGNodeEvent" and msg.getField() = "outbox"
            out = msg.getData()
            send = transfer(base + "/realtime/v1/api/broadcast", key, port)
            body = { messages: [{ topic: "pf-pair-" + m.top.room, event: out.event, payload: out.payload, private: false }] }
            send.AsyncPostFromString(FormatJson(body))
            sending[send.GetIdentity().toStr()] = send ' keep it alive until it finishes
        end if
    end while
end sub

function transfer(url as String, key as String, port as Object) as Object
    t = CreateObject("roUrlTransfer")
    t.SetUrl(url)
    t.SetCertificatesFile("common:/certs/ca-bundle.crt")
    t.InitClientCertificates()
    t.AddHeader("apikey", key)
    t.AddHeader("Content-Type", "application/json")
    t.RetainBodyOnError(true)
    t.SetMessagePort(port)
    return t
end function
