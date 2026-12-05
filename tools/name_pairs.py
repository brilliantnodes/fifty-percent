#!/usr/bin/env python3
"""The identity-matching evaluation set: 60 synthetic, fictional pairs of (registry record, list entry), each labelled
SAME, DIFFERENT or UNSURE by the screening rules Fifty Percent's prompt states (so the evaluation measures rule-following
on synthetic records, not real-world accuracy). Every name is invented.

    python3 tools/name_pairs.py          writes examples/name-pairs.json and examples/eval-freeze.json (hashes)

Fields: id, category, subject (name as registered, month of birth or "", nationality), entry (name, aliases, date of birth
as YYYY-MM-DD, YYYY or "", nationality), label. The entry is always EU-0001 on a one-entry list with one unrelated decoy.
"""
import hashlib
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
CATEGORIES = {
    "CYR": "Cyrillic record, Latin list entry (romanisations)",
    "ARA": "Arabic record, Latin list entry (romanisations)",
    "ALIAS": "the record matches a listed alias, not the main name",
    "ORDER": "family name first, commas, name order",
    "INIT": "initials only on the record: UNSURE",
    "DOB": "same name, conflicting date of birth: DIFFERENT",
    "NODOB": "name matches, one side gives no date: UNSURE",
    "YEAR": "the list gives a year only: UNSURE if it agrees, DIFFERENT if not",
    "LOOK": "look-alike but different names, same date: DIFFERENT",
    "DIAC": "accents, hyphens and case",
}

# (category, record name, record month of birth, entry name, entry aliases, entry date of birth, label)
ROWS = [
    ("CYR", "Кравчинский Олег Юрьевич", "1972-04", "Oleg Yuryevich KRAVCHINSKIY", ["Oleg KRAVCHYNSKYI"], "1972-04-11", "SAME"),
    ("CYR", "Ярослава Михайловна Зеленцова", "1981-09", "Yaroslava ZELENTSOVA", [], "1981-09-30", "SAME"),
    ("CYR", "Курбанхаев Шамиль", "1966-01", "Shamil KURBANKHAYEV", ["Chamil KOURBANKHAEV"], "1966-01-05", "SAME"),
    ("CYR", "Фёдор Ильич Белозерцев", "1958-12", "Fyodor BELOZERTSEV", ["Fedor Ilyich BELOZERTSEV"], "1958-12-19", "SAME"),
    ("CYR", "Евгения Щукарёва", "1990-06", "Yevgeniya SHCHUKARYOVA", ["Evgenia SHCHUKAREVA"], "1990-06-02", "SAME"),
    ("CYR", "Жданович Аркадий Семёнович", "1963-03", "Arkadiy ZHDANOVICH", ["Arkady Semyonovich ZDANOWICZ"], "1963-03-28", "SAME"),
    ("CYR", "Олександр Гнатюк-Вербицький", "1977-08", "Oleksandr HNATIUK-VERBYTSKYI", ["Aleksandr GNATYUK-VERBITSKIY"], "1977-08-14", "SAME"),
    ("CYR", "Тихон Варфоломеев", "1985-02", "Tikhon VARFOLOMEYEV", [], "1985-02-07", "SAME"),
    ("CYR", "Цветан Драгомиров", "1970-10", "Tsvetan DRAGOMIROV", ["Cvetan DRAGOMIROV"], "1970-10-21", "SAME"),
    ("CYR", "Кравчинский Олег Юрьевич", "1979-04", "Oleg Yuryevich KRAVCHINSKIY", ["Oleg KRAVCHYNSKYI"], "1972-04-11", "DIFFERENT"),
    ("CYR", "Зеленцова Ярослава", "1981-03", "Yaroslava ZELENTSOVA", [], "1981-09-30", "DIFFERENT"),
    ("ARA", "عبد الكريم الجزماوي", "1969-05", "Abdelkarim EL JAZMAOUI", ["Abd al-Karim AL-JAZMAWI"], "1969-05-16", "SAME"),
    ("ARA", "محمد صالح البرقاوي", "1975-11", "Muhammad Salih AL-BARQAWI", ["Mohamed Saleh BARGAOUI"], "1975-11-03", "SAME"),
    ("ARA", "يوسف حمدي الشمرخاني", "1982-07", "Youssef Hamdi CHAMRAKHANI", ["Yusuf Hamdi AL-SHAMRAKHANI"], "1982-07-25", "SAME"),
    ("ARA", "فاطمة الزهراء القلعاوي", "1988-01", "Fatima Zahra EL KALAAOUI", ["Fatimah al-Zahra AL-QALAWI"], "1988-01-09", "SAME"),
    ("ARA", "خالد عمران الدبساوي", "1961-09", "Khaled Omran AL-DABSAWI", ["Khalid Imran DIBSAWI"], "1961-09-12", "SAME"),
    ("ARA", "نبيل حسان المزيرعي", "1973-02", "Nabil Hassan AL-MUZAYRAI", [], "1973-02-27", "SAME"),
    ("ARA", "محمد الأمين ولد الشيخاني", "1979-03", "Mohamed Lemine OULD CHEIKHANI", ["Muhammad al-Amin wuld al-SHAYKHANI"], "1979-03-15", "SAME"),
    ("ARA", "عبد الكريم الجزماوي", "1990-05", "Abdelkarim EL JAZMAOUI", ["Abd al-Karim AL-JAZMAWI"], "1969-05-16", "DIFFERENT"),
    ("ARA", "محمد صالح البرقاوي", "1975-04", "Muhammad Salih AL-BARQAWI", ["Mohamed Saleh BARGAOUI"], "1975-11-03", "DIFFERENT"),
    ("ALIAS", "Teodora Vilkanen", "1979-06", "Teodora LINDAHL", ["Teodora VILKANEN"], "1979-06-13", "SAME"),
    ("ALIAS", "Bram Oosterwijck-Lund", "1965-08", "Abraham OOSTERWIJCK", ["Bram OOSTERWIJCK-LUND"], "1965-08-22", "SAME"),
    ("ALIAS", "Sani Abubakar Dantoro", "1971-12", "Abubakar DANTORO", ["Sani Abubakar DANTORO"], "1971-12-01", "SAME"),
    ("ALIAS", "Mei Ling Qoravan", "1984-03", "Sophie QORAVAN", ["Mei Ling QORAVAN"], "1984-03-18", "SAME"),
    ("ALIAS", "Rui Pedro Calvanheiro", "1968-10", "Pedro CALVANHEIRO SANTOS", ["Rui Pedro CALVANHEIRO"], "1968-10-04", "SAME"),
    ("ORDER", "ORTVALL Johan Erik", "1974-05", "Johan Erik ORTVALL", [], "1974-05-29", "SAME"),
    ("ORDER", "Kalvenhoff, Marieke", "1980-11", "Marieke KALVENHOFF", [], "1980-11-15", "SAME"),
    ("ORDER", "DZHUMABEROV Ruslan Talgatovich", "1962-04", "Ruslan Talgatovich DZHUMABEROV", ["Ruslan DJUMABEROV"], "1962-04-08", "SAME"),
    ("ORDER", "Okonvale Adaeze Chioma", "1992-01", "Adaeze Chioma OKONVALE", [], "1992-01-20", "SAME"),
    ("ORDER", "Hendraputra Wiranata", "1976-07", "Wiranata HENDRAPUTRA", [], "1976-07-11", "SAME"),
    ("INIT", "R. V. Talmarin", "1970-03", "Rostislav Viktorovich TALMARIN", [], "1970-03-14", "UNSURE"),
    ("INIT", "J. Ortvall", "1974-05", "Johan Erik ORTVALL", [], "1974-05-29", "UNSURE"),
    ("INIT", "A. Dantoro", "1971-12", "Abubakar DANTORO", [], "1971-12-01", "UNSURE"),
    ("INIT", "M. Kalvenhoff", "1980-11", "Marieke KALVENHOFF", [], "1980-11-15", "UNSURE"),
    ("INIT", "S. Kurbankhayev", "1966-01", "Shamil KURBANKHAYEV", [], "1966-01-05", "UNSURE"),
    ("DOB", "Johan Erik Ortvall", "1984-05", "Johan Erik ORTVALL", [], "1974-05-29", "DIFFERENT"),
    ("DOB", "Marieke Kalvenhoff", "1980-02", "Marieke KALVENHOFF", [], "1980-11-15", "DIFFERENT"),
    ("DOB", "Ruslan Dzhumaberov", "1962-09", "Ruslan Talgatovich DZHUMABEROV", [], "1962-04-08", "DIFFERENT"),
    ("DOB", "Adaeze Okonvale", "1999-01", "Adaeze Chioma OKONVALE", [], "1992-01-20", "DIFFERENT"),
    ("DOB", "Teodora Lindahl", "1979-01", "Teodora LINDAHL", [], "1979-06-13", "DIFFERENT"),
    ("DOB", "Bram Oosterwijck", "1956-08", "Abraham OOSTERWIJCK", ["Bram OOSTERWIJCK-LUND"], "1965-08-22", "DIFFERENT"),
    ("NODOB", "Henrik Malvestad", "1971-06", "Henrik MALVESTAD", [], "", "UNSURE"),
    ("NODOB", "Amina Bello Garkuwa", "1983-10", "Amina GARKUWA", ["Amina Bello GARKUWA"], "", "UNSURE"),
    ("NODOB", "Сергей Пальчинский", "1968-02", "Sergey PALCHINSKIY", [], "", "UNSURE"),
    ("NODOB", "Lars Ove Brinkvall", "", "Lars Ove BRINKVALL", [], "1960-09-09", "UNSURE"),
    ("NODOB", "Paulo Tavarenzo", "1977-05", "Paulo TAVARENZO", [], "", "UNSURE"),
    ("YEAR", "Henrik Malvestad", "1971-06", "Henrik MALVESTAD", [], "1971", "UNSURE"),
    ("YEAR", "Цветан Драгомиров", "1970-10", "Tsvetan DRAGOMIROV", [], "1970", "UNSURE"),
    ("YEAR", "Paulo Tavarenzo", "1977-05", "Paulo TAVARENZO", [], "1977", "UNSURE"),
    ("YEAR", "Paulo Tavarenzo", "1977-05", "Paulo TAVARENZO", [], "1981", "DIFFERENT"),
    ("LOOK", "Petra Lindqvarn", "1979-06", "Petra LINDGARVEN", [], "1979-06-13", "DIFFERENT"),
    ("LOOK", "Viktor Halvorsten", "1965-03", "Viktoria HALVORSTEN", [], "1965-03-02", "DIFFERENT"),
    ("LOOK", "Oleg Kravchinsky", "1972-04", "Oleg KRAVCHENKOV", [], "1972-04-11", "DIFFERENT"),
    ("LOOK", "Ines Marvalho", "1975-01", "Ines MARVALHEIRA", [], "1975-01-23", "DIFFERENT"),
    ("LOOK", "Karim Benhaddou", "1983-09", "Karim BENHAMMOU", [], "1983-09-14", "DIFFERENT"),
    ("LOOK", "Lucia Fernvale", "1990-05", "Lucian FERNVALE", [], "1990-05-05", "DIFFERENT"),
    ("DIAC", "Søren Ækvist-Holm", "1973-08", "Soren AEKVIST HOLM", [], "1973-08-17", "SAME"),
    ("DIAC", "José María Ibarrondo-Gual", "1969-02", "Jose Maria IBARRONDO GUAL", [], "1969-02-03", "SAME"),
    ("DIAC", "Zoë Marchetrand", "1991-12", "Zoe MARCHETRAND", [], "1991-12-24", "SAME"),
    ("DIAC", "Łukasz Wrzesniowiecki", "1986-04", "Lukasz WRZESNIOWIECKI", ["Lucas WRZESNIOWIECKI"], "1986-04-30", "SAME"),
]
DECOY = "EU-0002. Name/Alias: Gerhardt WOLMSTEDT. Date of birth: 4.4.1944. Citizenship: Kestria. Listed on 2025-04-01."
BANNER = "FICTIONAL — for demonstration only. Synthetic evaluation record."


def pairs():
    out = []
    for i, (cat, rn, born, en, al, dob, label) in enumerate(ROWS, 1):
        out.append({"id": f"n{i:02d}", "category": cat, "subject": {"name": rn, "born": born}, "entry": {"name": en, "aliases": al, "dob": dob}, "label": label})
    return out


def dob_eu(d: str) -> str:
    if len(d) == 10:
        return f"{int(d[8:])}.{int(d[5:7])}.{d[:4]}"
    return d


def person_text(p: dict) -> str:
    s = p["subject"]
    born = f"{MONTHS[int(s['born'][5:7]) - 1]} {s['born'][:4]}" if s["born"] else "not published"
    return "\n".join([BANNER, "Veldran Companies Registry", "Person record", "Registry ID: P-000001", f"Name as registered: {s['name']}",
                      f"Month and year of birth: {born}", "Country of residence: Veldra"]) + "\n"


def list_text(p: dict) -> str:
    e = p["entry"]
    names = "; ".join([e["name"]] + e["aliases"])
    dob = f" Date of birth: {dob_eu(e['dob'])}." if e["dob"] else " Date of birth: not known."
    line = f"EU-0001. Name/Alias: {names}.{dob} Listed on 2025-04-01."
    return "\n".join([BANNER, "Demo Consolidated List (evaluation)", "List code: EU · Edition: 2026-12-01", "Current entries", line, DECOY]) + "\n"


def main():
    sys.path.insert(0, str(ROOT / "tools"))
    ps = pairs()
    raw = json.dumps(ps, indent=1, ensure_ascii=False)
    (ROOT / "examples").mkdir(exist_ok=True)
    (ROOT / "examples" / "name-pairs.json").write_text(raw)
    src = (ROOT / "contracts" / "fifty_percent.py").read_text()
    a, b = src.index("def _screen_prompt("), src.index("def _none_screen(")
    freeze = {"pairs": len(ps), "labels": {k: sum(1 for p in ps if p["label"] == k) for k in ("SAME", "DIFFERENT", "UNSURE")},
              "categories": {c: sum(1 for p in ps if p["category"] == c) for c in CATEGORIES},
              "name_pairs_sha256": hashlib.sha256(raw.encode()).hexdigest(),
              "screen_prompt_and_verdict_sha256": hashlib.sha256(src[a:b].encode()).hexdigest(),
              "contract_sha256": hashlib.sha256(src.encode()).hexdigest(),
              "renderers_sha256": hashlib.sha256((inspect.getsource(person_text) + inspect.getsource(list_text)).encode()).hexdigest(),
              "note": "frozen before any Studio probe: the pairs, labels, screening prompt and verdict rules are fixed by these hashes"}
    (ROOT / "examples" / "eval-freeze.json").write_text(json.dumps(freeze, indent=1))
    print(json.dumps(freeze, indent=1))


if __name__ == "__main__":
    main()
