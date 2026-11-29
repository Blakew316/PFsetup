' Product-code matching. Same rules as the Android TV app (Barcode.kt), the website
' (match.js) and the drive builder (barcode.py), pinned by spec/barcode-vectors.json.

function pfMatchKey(raw as Dynamic) as String
    if raw = invalid then return ""
    text = raw.toStr().trim()
    text = CreateObject("roRegex", "^\][A-Za-z][0-9]", "").replace(text, "")   ' scanner AIM prefix
    decimal = CreateObject("roRegex", "^(\d+)\.0+$", "").match(text)         ' Excel: 71234567890.0
    if decimal.count() > 1
        text = decimal[1]
    else
        sci = CreateObject("roRegex", "^(\d)\.(\d+)[eE]\+?(\d+)$", "").match(text)   ' Excel: 7.1234567890E+10
        if sci.count() > 3
            shift = Int(Val(sci[3])) - Len(sci[2])
            if shift >= 0 then text = sci[1] + sci[2] + String(shift, "0")
        end if
    end if
    text = UCase(CreateObject("roRegex", "[^A-Za-z0-9]", "").replaceAll(text, ""))
    if CreateObject("roRegex", "^\d+$", "").isMatch(text)
        text = CreateObject("roRegex", "^0+", "").replace(text, "")
        if text = "" then text = "0"
    end if
    return text
end function

' Video file names that carry their own codes: "071234567890+BP2453__Light Brigade.mp4".
' Returns { codes, name } or invalid. Same rules as FileNames.kt and naming.py.
function pfParseVideoName(fileName as String) as Dynamic
    parts = CreateObject("roRegex", "^(.+)\.([A-Za-z0-9]+)$", "").match(fileName)
    if parts.count() < 3 then return invalid
    ext = LCase(parts[2])
    if ext <> "mp4" and ext <> "m4v" and ext <> "mkv" and ext <> "mov" then return invalid
    if Left(fileName, 1) = "." or Instr(1, fileName, ".part") > 0 then return invalid
    stem = parts[1]
    codePart = ""
    name = ""
    split = CreateObject("roRegex", "^(.*?)__(.*)$", "").match(stem)
    if split.count() > 2
        codePart = split[1]
        name = split[2].trim()
    else if CreateObject("roRegex", "^\d{6,14}$", "").isMatch(stem)
        codePart = stem
    else
        return invalid
    end if
    codes = []
    isCode = CreateObject("roRegex", "^[A-Za-z0-9]+$", "")
    for each c in codePart.split("+")
        if isCode.isMatch(c) then codes.push(c)
    end for
    if codes.count() = 0 then return invalid
    if name = "" then name = codes[0]
    return { codes: codes, name: name }
end function
