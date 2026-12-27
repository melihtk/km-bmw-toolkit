"""Optional offline Chromium integration test, run from the project root."""
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from playwright.sync_api import sync_playwright, expect

with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    root = Path(folder)
    html = root/"KM.html"
    subprocess.run([sys.executable, "-m", "kmtoolkit", "dashboard", "evo4", str(html)], check=True)
    browser = pw.chromium.launch(executable_path=os.environ.get("KM_CHROMIUM"))
    expect.set_options(timeout=60000)
    page = browser.new_page(offline=True)
    page.set_default_timeout(60000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(html.as_uri()+"#e92",wait_until="domcontentloaded")
    assert page.locator("#profileTitle").inner_text().startswith("E92")
    assert page.locator(".reading b").all_text_contents() == ["—"]*4
    slot = page.locator("#slots select").first
    slot.select_option("voltage")
    page.get_by_role("tab", name="Aufladung").click()
    slot.select_option("rpm")
    with page.expect_download() as download:
        page.click("#saveLayout")
    saved = root/"pages.json"
    download.value.save_as(saved)
    config = json.loads(saved.read_text())
    assert config["pages"]["Übersicht"][0]=="voltage" and config["pages"]["Aufladung"][0]=="rpm"
    assert len(config["pages"])==3 and set(config)=={"schema","pages"}
    page.reload(wait_until="domcontentloaded")
    assert slot.input_value()=="rpm"
    page.set_input_files("#openLayout", saved)
    expect(page.locator("#layoutMsg")).to_contain_text("geladen")
    assert slot.input_value()=="voltage"
    config["pages"]["Diesel"][0]="unknown"
    saved.write_text(json.dumps(config))
    page.set_input_files("#openLayout", saved)
    expect(page.locator("#layoutMsg")).to_contain_text("Ungültig")
    assert slot.input_value()=="voltage"
    page.click("#undo")
    assert slot.input_value()=="rpm"
    page.click("#demo")
    assert "—" not in page.locator(".reading b").all_text_contents()
    page.click("#actual")
    assert page.locator(".reading b").all_text_contents() == ["—"]*4
    csv=Path("docs/Replay-Simulation.csv")
    page.set_input_files("#csvInput",csv)
    expect(page.locator("#status")).to_contain_text("CSV")
    assert page.locator(".reading b").all_text_contents()==["820","0","35","—"]
    assert page.locator(".reading span").all_text_contents()==["U/min","km/h","°C",""]
    page.click("#play")
    expect(page.locator("#play")).to_have_attribute("aria-pressed","false")
    assert page.locator(".reading b").all_text_contents()==["1.450","27","35","29"] or page.locator(".reading b").all_text_contents()==["1450","27","35","29"]
    bad=root/"bad.csv"
    bad.write_text(csv.read_text().replace("speed_kmh","speed_mph"))
    page.set_input_files("#csvInput",bad)
    expect(page.locator("#csvMsg")).to_contain_text("abgelehnt")
    assert page.locator(".reading b").all_text_contents()==["—"]*4
    for width in (320,390,768):
        page.set_viewport_size({"width":width,"height":850})
        print("lab width",width,page.evaluate("document.documentElement.scrollWidth"))
    page.select_option("#layout","e46")
    assert page.locator("#loadLog").is_visible()
    assert page.locator(".reading b").all_text_contents()==["—"]*4
    page.set_input_files("#logInput",Path("docs/E46-Simulation.csv"))
    expect(page.locator("#status")).to_contain_text("DATEI")
    assert page.locator(".reading b").all_text_contents()==["810","0","41","22"]
    page.click("#play")
    expect(page.locator("#play")).to_have_attribute("aria-pressed","false")
    assert page.locator(".reading b").all_text_contents()[-3:]==["5","41","22"]
    page.set_input_files("#openLayout",saved)
    expect(page.locator("#layoutMsg")).to_contain_text("Ungültig")
    with page.expect_download() as d:
        page.click("#saveLayout")
    assert json.loads(d.value.path().read_text())["schema"]=="km.e46/1"
    page.set_input_files("#logInput",bad)
    expect(page.locator("#csvMsg")).to_contain_text("abgelehnt")
    assert page.locator(".reading b").all_text_contents()==["—"]*4
    page.select_option("#layout","e92")
    assert not page.locator("#loadLog").is_visible()
    print("PASS E46 offline log, schema isolation, replay and invalid input")
    assert not errors, errors
    browser.close()
    print("PASS E92 offline Chromium, export, reload, import, invalid file, undo, simulation")
