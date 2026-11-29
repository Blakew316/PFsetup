' PF Fireworks for Roku. Scans arrive from the paired phone (see RelayTask) or, for testing,
' from a computer on the same network:
'   curl -d '' "http://<roku-ip>:8060/input?code=071234567890"
sub Main(args as Dynamic)
    screen = CreateObject("roSGScreen")
    port = CreateObject("roMessagePort")
    screen.setMessagePort(port)
    scene = screen.CreateScene("MainScene")
    screen.show()

    input = CreateObject("roInput")
    input.setMessagePort(port)

    while true
        msg = wait(0, port)
        kind = type(msg)
        if kind = "roSGScreenEvent"
            if msg.isScreenClosed() then return
        else if kind = "roInputEvent"
            if msg.isInput()
                info = msg.getInfo()
                if info <> invalid and info.code <> invalid then scene.ecpScan = info.code.toStr()
            end if
        end if
    end while
end sub
