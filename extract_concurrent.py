"""
并发版提取脚本 — 使用 ThreadPoolExecutor
"""
import json, re, time, urllib.request, urllib.parse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup
from markdownify import markdownify as md

API_BASE = "https://squad.fandom.com/api.php"
BASE_OUTPUT = Path("D:/Program_Project/other/squad_wiki_kb")
TRANSLATION_SUFFIXES = ['/fr','/de','/zh','/ru','/it','/es','/ko','/ja','/pt','/pl','/tr']
MAX_WORKERS = 2

ALL_CATEGORIES = [
    "Factions", "Equipment", "Grenades", "Explosives", "Cosmetics", "Spawn points",
    "Maps", "Deployables", "Units", "Commander vehicles",
    "Vehicle armaments", "Vehicle armor", "Vehicle infosheets",
    "Anti-Tank Launchers", "Grenade Launchers", "Melee Weapons", "Anti-Tank Missiles",
    "Weapons", "Vehicles",
    "Short Rifles and Carbines", "Bullpups", "Automatic Rifles", "Battle Rifles",
    "Full-Length Rifles", "Designated Marksman Rifles", "Sniper Rifles",
    "Light Machine Guns", "Medium Machine Guns", "Heavy Machine Guns",
    "Pistols", "Submachine Guns", "Shotguns",
    "Autocannons", "Mines", "Armor hunters", "Mobile gun systems", "Anti-air vehicles",
    "Main battle tanks", "Light attack vehicles", "Armored personnel carriers",
    "Infantry fighting vehicles", "Helicopters", "Transport vehicles",
    "Gameplay",
]


def api_call(params):
    params["format"] = "json"
    url = API_BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "SquadWikiKB/2.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())


def fetch_category_pages(category):
    pages, cmcontinue = [], None
    while True:
        params = {"action":"query","list":"categorymembers","cmtitle":f"Category:{category}","cmlimit":"max","cmtype":"page"}
        if cmcontinue: params["cmcontinue"] = cmcontinue
        data = api_call(params)
        for m in data.get("query",{}).get("categorymembers",[]):
            title = m["title"]
            if not any(title.endswith(s) for s in TRANSLATION_SUFFIXES):
                pages.append(title)
        if "continue" in data: cmcontinue = data["continue"]["cmcontinue"]
        else: break
    return pages


def clean_html(html):
    soup = BeautifulSoup(html,"html.parser")
    for sel in [".mw-editsection,.mw-editsection-visualeditor","#toc,.toc",
                 "a[data-tracking-label*='log-in']",".navbox,.navbox-title",
                 "script,noscript,style",".mw-collapsible-toggle,.mw-collapsible-toggle-default"]:
        for el in soup.select(sel): el.decompose()
    
    for h2 in soup.find_all("h2"):
        span = h2.find("span", class_="mw-headline")
        if span and span.get_text(strip=True).lower()=="gallery":
            nxt = h2.find_next_sibling()
            while nxt:
                if nxt.name == "h2": break
                rmv=nxt; nxt=nxt.find_next_sibling(); rmv.decompose()
            h2.decompose()
    
    # Extract nested tables
    count = 0
    while True:
        nested = soup.select_one("td > table, th > table")
        if nested is None or count > 50: break
        cell = nested.parent
        if cell is None: nested.decompose(); count+=1; continue
        parent_table = cell
        while parent_table and parent_table.name != "table": parent_table = parent_table.parent
        if parent_table is None: nested.decompose(); count+=1; continue
        caption = ""
        row = cell
        while row and row.name != "tr": row = row.parent
        if row:
            th = row.find("th")
            if th: caption = th.get_text(strip=True)
        if not caption or caption == "Show/Hide table":
            th_inner = nested.find("th")
            if th_inner: caption = th_inner.get_text(strip=True)
        nested_table = nested.extract()
        ref = soup.new_string(f"({caption or 'detail'} — see below)")
        cell.insert(0, ref)
        wrapper = soup.new_tag("div"); wrapper["class"] = "extracted-table"
        h4 = soup.new_tag("h4"); h4.string = caption or "Details"
        wrapper.append(h4); wrapper.append(nested_table)
        try: parent_table.insert_after(wrapper)
        except ValueError:
            gp = parent_table.parent
            if gp:
                idx = list(gp.contents).index(parent_table)
                gp.insert(idx + 1, wrapper)
            else: parent_table.append(wrapper)
        count += 1
    
    for el in soup.find_all(string=re.compile(r"Show/Hide table")): el.replace_with("")
    return str(soup)


def process_page(title, out_dir):
    safe_name = re.sub(r'[<>:"/\\|?*]','_',title)
    out_path = out_dir / f"{safe_name}.md"
    if out_path.exists():
        return {"title":title,"status":"skip"}
    
    try:
        data = api_call({"action":"parse","page":title,"prop":"text","disablelimitreport":"1"})
    except Exception as e:
        return {"title":title,"status":"error","reason":str(e)[:80]}
    
    if "error" in data:
        return {"title":title,"status":"error","reason":data["error"].get("info","parse error")[:80]}
    
    html = data["parse"]["text"]["*"]
    html_clean = clean_html(html)
    md_text = md(html_clean, heading_style="ATX", bullets="-", strip=["img","style"])
    md_text = re.sub(r"\n{4,}","\n\n\n",md_text).strip()
    md_text = re.sub(r"^\|\s*\|\s*\|?\s*$","",md_text,flags=re.MULTILINE)
    md_text = re.sub(r"\n{4,}","\n\n\n",md_text)
    md_text = f"---\ntitle: {title}\nsource: https://squad.fandom.com/wiki/{title.replace(' ','_')}\n---\n\n{md_text}\n"
    out_path.write_text(md_text, encoding="utf-8")
    return {"title":title,"status":"ok","size_kb":round(len(md_text)/1024,1)}


def extract_category(category):
    """并发提取一个分类的所有页面"""
    print(f"\n📁 {category}")
    pages = fetch_category_pages(category)
    out_dir = BASE_OUTPUT / category.replace(" ","_")
    out_dir.mkdir(parents=True,exist_ok=True)
    
    existing_titles = {p.stem for p in out_dir.glob("*.md")}
    todo = [p for p in pages if re.sub(r'[<>:"/\\|?*]','_',p) not in existing_titles]
    print(f"   Total: {len(pages)} | Existing: {len(existing_titles)} | To do: {len(todo)}")
    
    if not todo:
        return 0, 0
    
    ok = skip = err = 0
    done = 0
    
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(process_page, title, out_dir): title for title in todo}
        for future in as_completed(futures):
            done += 1
            try:
                r = future.result()
                if r["status"] == "ok":
                    ok += 1
                elif r["status"] == "skip":
                    skip += 1
                else:
                    print(f"\n  ⚠️  {r['title']}: {r.get('reason','')}")
                    err += 1
            except Exception as e:
                title = futures[future]
                print(f"\n  ⚠️  {title}: {e}")
                err += 1
            
            if done % 10 == 0 or done == len(todo):
                print(f"\r  [{done}/{len(todo)}] ok={ok} skip={skip} err={err}", end="", flush=True)
    
    print(f"\r  ✅ [{len(todo)}/{len(todo)}] ok={ok} skip={skip} err={err}                ")
    return ok, err


def main():
    import sys
    start_cat = sys.argv[1] if len(sys.argv) > 1 else None
    
    print("=" * 55)
    print(f"Squad Wiki → Markdown (concurrent x{MAX_WORKERS})")
    print("=" * 55)
    
    grand_ok = grand_err = 0
    started = (start_cat is None)
    
    for cat in ALL_CATEGORIES:
        if not started:
            if cat.lower() == start_cat.lower():
                started = True
            else:
                continue
        
        ok, err = extract_category(cat)
        grand_ok += ok
        grand_err += err
    
    print(f"\n{'='*55}")
    print(f"DONE — extracted {grand_ok} pages, {grand_err} errors")
    print(f"Output: {BASE_OUTPUT}")
    print(f"{'='*55}")


if __name__ == "__main__":
    main()
