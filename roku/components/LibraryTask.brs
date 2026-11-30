sub init()
    m.top.functionName = "watch"
end sub

sub watch()
    port = CreateObject("roMessagePort")
    fs = CreateObject("roFileSystem")
    fs.SetMessagePort(port)
    m.top.observeField("quit", port) ' set when the TV is switched off: end the thread
    last = ""
    while true
        lib = findLibrary(fs)
        signature = lib.base + "|" + lib.products.count().toStr()
        if signature <> last
            last = signature
            m.top.library = lib
        end if
        ' a drive event, or a slow re-check in case one was missed
        msg = wait(10000, port)
        if type(msg) = "roSGNodeEvent" and msg.getField() = "quit" then return
    end while
end sub

function findLibrary(fs as Object) as Object
    for each volume in fs.GetVolumeList()
        if Left(LCase(volume), 3) = "ext" or Left(LCase(volume), 3) = "usb"
            for each folder in ["PFFireworks", "pffireworks", "PFFIREWORKS"]
                base = volume + "/" + folder
                if fs.Exists(base) then return readLibrary(fs, base)
            end for
        end if
    end for
    return { found: false, base: "", products: [], store: "", idle: "" }
end function

function readLibrary(fs as Object, base as String) as Object
    products = []
    known = {}
    storeName = ""

    ' catalog.json from the drive builder: names, brands, prices and codes
    text = ReadAsciiFile(base + "/catalog.json")
    if text <> ""
        catalog = ParseJson(text)
        if catalog <> invalid
            if catalog.store <> invalid and catalog.store.name <> invalid then storeName = catalog.store.name
            if catalog.products <> invalid
                for each p in catalog.products
                    if p.video <> invalid and p.video <> ""
                        products.push(product(base, p.video, p.name, p.codes, p.brand, p.category, p.price, p.shots, p.effects))
                        known[LCase(p.video)] = true
                    end if
                end for
            end if
        end if
    end if

    ' videos named by code (what the download scripts make) need no catalog at all
    listing = fs.GetDirectoryListing(base + "/videos")
    if listing <> invalid
        for each fileName in listing
            rel = "videos/" + fileName
            if not known.DoesExist(LCase(rel))
                parsed = pfParseVideoName(fileName)
                if parsed <> invalid then products.push(product(base, rel, parsed.name, parsed.codes, "", "", "", invalid, invalid))
            end if
        end for
    end if

    idle = ""
    if fs.Exists(base + "/media/idle.mp4") then idle = base + "/media/idle.mp4"
    return { found: true, base: base, products: products, store: storeName, idle: idle }
end function

function product(base, rel, name, codes, brand, category, price, shots, effects) as Object
    p = { rel: rel, url: base + "/" + rel, name: asText(name), brand: asText(brand), category: asText(category), price: asText(price), codes: [], facts: "" }
    if codes <> invalid
        for each c in codes
            p.codes.push(c.toStr())
        end for
    end if
    facts = []
    if shots <> invalid and shots.toStr() <> "" then facts.push(shots.toStr() + " shots")
    if effects <> invalid and type(effects) = "roArray" and effects.count() > 0 then facts.push(effects.join(", "))
    p.facts = facts.join("   ·   ")
    return p
end function

function asText(value) as String
    if value = invalid then return ""
    return value.toStr()
end function
