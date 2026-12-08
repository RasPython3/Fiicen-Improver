import base64
import os
import glob
import shutil
import zipfile
import json
import re
import urllib
import urllib.request

about_html = ""
testers = []

def fetch_testers():
    with open("./testers.txt", mode="r", encoding="utf-8") as f:
        tester_names = f.read().split("\n")

    for name in tester_names:
        if len(name) == 0:
            continue

        try:
            req = urllib.request.Request(f"https://fiicen.jp/api/v2/accounts/info/{name}/", headers={"User-Agent": "FiicenImproverBuilder"})
            with urllib.request.urlopen(req):
                pass
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise RuntimeError(f"tester not found: {name}")
            else:
                raise RuntimeError(f"got {e.code} when checking tester '{name}':\n" + e.fp.read().decode("utf-8"))

    print(f"found {len(tester_names)} testers")

    return tester_names

def zip_files(directory, output):
    files = glob.glob("**", root_dir=directory, recursive=True)
    dirs = glob.glob("**/", root_dir=directory, recursive=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file in files:
            if file not in dirs and file + os.sep not in dirs:
                zf.write(f"{directory}/{file}", arcname=file.replace(os.sep, "/"))

def build_common(basedir):
    shutil.copy("LICENSE", f"{basedir}/LICENSE")
    
    with open(f"{basedir}/about.html", mode="w", encoding="utf-8") as f:
        f.write(about_html)

    with open(f"{basedir}/js/injected.js", mode="r+", encoding="utf-8") as f:
        js = f.read()
        f.seek(0)
        f.write(js.replace("/* TESTERS */", ",".join(f"\"{name}\"" for name in testers)))

def build_chromium():
    build_common("build/chromium/Fiicen-Improver")
    
    manifest = ""
    with open("build/chromium/Fiicen-Improver/manifest.json", mode="r", encoding="utf-8") as f:
        manifest = json.load(f)

    with open("chrome-publickey.pem", mode="r", encoding="utf-8") as f:
        manifest["key"] = re.match(r"^-----BEGIN PUBLIC KEY-----\n((?:\s|\S)*)-----END PUBLIC KEY-----\n*$", f.read(), flags=re.MULTILINE).groups()[0].replace("\n", "")

    with open("build/chromium/Fiicen-Improver/manifest.json", mode="w", encoding="utf-8") as f:
        manifest = json.dump(manifest, f)

def build_firefox():
    build_common("build/firefox")

    manifest = ""
    with open("build/firefox/manifest.json", mode="r", encoding="utf-8") as f:
        manifest = json.load(f)

    manifest["background"] = {
        "scripts": [
            "js/background.js"
        ]
    }
    manifest["browser_specific_settings"] = {
        "gecko": {
            "id": "FiicenImprover@RasPython3"
        }
    }

    with open("build/firefox/manifest.json", mode="w", encoding="utf-8") as f:
        manifest = json.dump(manifest, f)

def build_orion():
    build_common("build/orion")

    manifest = ""
    with open("build/orion/manifest.json", mode="r", encoding="utf-8") as f:
        manifest = json.load(f)

    manifest["permissions"] = ["storage", "webRequest", "webRequestBlocking"]
    del manifest["declarative_net_request"]

    # startup.js is not working well on Orion
    manifest["content_scripts"].pop(0)

    with open("build/orion/manifest.json", mode="w", encoding="utf-8") as f:
        manifest = json.dump(manifest, f)

    with open("build/orion/js/background.js", mode="r", encoding="utf-8") as f:
        backgroundjs = f.read()
    with open("build/orion/js/index.js", mode="r", encoding="utf-8") as f:
        indexjs = f.read()
    with open("build/orion/qr-button.html", mode="r", encoding="utf-8") as f:
        qrbutton = f.read()
    with open("build/orion/images/quoteCircle.svg", mode="r", encoding="utf-8") as f:
        quote_circle_svg = f.read()

    for badge in glob.glob("**", root_dir="build/orion/images/badges"):
        badgename = badge.split(".")[0]
        with open(f"build/orion/images/badges/{badge}", mode="r", encoding="utf-8") as f:
            badgesrc = f.read()
        backgroundjs = backgroundjs.replace(f"/*{badgename} badge base64*/", base64.b64encode(badgesrc.encode()).decode())

    indexjs = indexjs.replace("/*qr-button.html*/", "value:\"data:text/html;base64,{}\"".format(base64.b64encode(qrbutton.encode()).decode()))
    indexjs = indexjs.replace("/*quoteCircle.svg*/", "value:\"data:image/svg+xml;base64,{}\"".format(base64.b64encode(quote_circle_svg.encode()).decode()))

    with open("build/orion/js/background.js", mode="w", encoding="utf-8") as f:
        f.write(backgroundjs)

    with open("build/orion/js/index.js", mode="w", encoding="utf-8") as f:
        f.write(indexjs)

def build_about():
    global about_html

    with open("src/manifest.json", encoding="utf-8", mode="r") as f:
        version = json.load(f)["version"]

    with open("src/about.html", encoding="utf-8", mode="r") as f:
        about_html = f.read()

    with open("LICENSE", encoding="utf-8", mode="r") as f:
        copyright = re.search(r"^Copyright\s+\(c\)\s+([0-9]+(?:-[0-9]+)?)\s+(.*)$", f.read(), flags=re.MULTILINE)

    about_html = about_html\
        .replace("<!--VERSION-->", version)\
        .replace("<!--COPYRIGHT-->", " ".join((copyright[1], copyright[2])))\
        .replace("<!--TESTERS-->", "\n".join(
            ["<li><a href=\"https://fiicen.jp/field/{0}\">@{0}</a></li>".format(tester) for tester in testers]
        ))

def build():
    try:
        shutil.rmtree("build")
    except:
        pass

    with open("src/manifest.json", mode="r", encoding="utf-8") as f:
        version = json.load(f)["version"]

    testers.extend(fetch_testers())
    build_about()

    os.makedirs("build/chromium")

    shutil.copytree("src", "build/chromium/Fiicen-Improver")
    build_chromium()
    zip_files("build/chromium", f"build/Fiicen-Improver_{version}.chromium.zip")

    shutil.copytree("src", "build/firefox")
    build_firefox()
    zip_files("build/firefox", f"build/Fiicen-Improver_{version}.firefox.xpi")

    shutil.copytree("src", "build/orion")
    build_orion()
    zip_files("build/orion", f"build/Fiicen-Improver_{version}.orion.zip")

if __name__ == "__main__":
    build()