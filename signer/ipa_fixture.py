"""Small synthetic IPA data for offline parser and update tests only."""
import io, zipfile, plistlib, struct
def fixture(build="11.1",version="0.3.3",tor=True,bundle="personal.nullbrowser.app"):
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w") as z:
        z.writestr("Payload/NULL.app/Info.plist",plistlib.dumps({
            "CFBundleIdentifier":bundle,"CFBundleExecutable":"NULL","CFBundlePackageType":"APPL",
            "CFBundleDisplayName":"NULL","CFBundleVersion":build,"CFBundleShortVersionString":version,
            "NULLTransport":"Tor" if tor else "HTTPS"}))
        z.writestr("Payload/NULL.app/NULL",struct.pack("<II",0xfeedfacf,0x0100000c)+b"fixture")
    return output.getvalue()
