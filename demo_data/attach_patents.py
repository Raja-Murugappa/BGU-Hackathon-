"""Gives 10 of the sample startups a (mock) patent. Run it AFTER make_demo.py; it is safe to run again (needs pymupdf).
The certificates in registries/patent_certificates are mock patents supplied for the hackathon: here they are treated
as owned by the sample startup. It (1) adds a patent card to the problems that had none, (2) adds the patent to the
startup's answers and replaces its patent_status.pdf by the certificate, (3) names the startup as the owner in
registries/patents.csv, with a short mock abstract (certificates have none)."""
import csv, io, json, pathlib, shutil

HERE = pathlib.Path(__file__).resolve().parent
CERT = HERE / "registries" / "patent_certificates"
PATENT_CARD = {"type": "patent", "text": "Patent preferred, not required", "pass_condition": {"patent_rule": "preferred"},
               "priority": "nice", "source": "department", "proof_needed": ["patent_status"], "check": ["patent_agent"], "weight": 5}

# problem file -> id of the patent card to add when the problem has none
NEW_CARDS = {"transport": "R-06", "education": "R-08", "public_safety_women": "R-07", "education_science": "R-07",
             "transport_displays": "R-06"}
# Problems where the department REQUIRES a granted patent: the card is a must and every applicant has one.
REQUIRED = ("public_safety_women", "transport_displays", "education_science")
REQUIRED_CARD = {**PATENT_CARD, "text": "Granted patent required: the company must own a granted patent for its solution",
                 "priority": "must", "weight": 10}

# Made-up patents for the applicants of those problems that have no supplied certificate:
# startup, number, title, filing date, mock abstract
MOCK = [
    ("PW2", "IN-DEMO-550002", "Wearable help button linked to a bus tracker", "2023-03-10", "A wearable help button linked to a bus tracker that sends an alert with location to a control room within seconds, reviewed by a person."),
    ("PW3", "IN-DEMO-550003", "In-bus help button for night routes", "2023-06-21", "An in-bus help button for women on night buses that sends an alert to a control room."),
    ("PW4", "IN-DEMO-550004", "Routing of help alerts from buses to a control room", "2023-09-05", "A method that routes a help alert from a bus to the control room and keeps the location data stored in India."),
    ("TD1", "IN-DEMO-550005", "Solar-assisted bus arrival display board", "2022-04-18", "A solar-assisted display board at a bus stop that shows bus arrival times from GPS positions and keeps working through a power cut."),
    ("TD2", "IN-DEMO-550006", "Publishing bus arrival times from GPS feeds", "2022-08-29", "A method to publish bus arrival times on display boards from bus GPS positions, with an open API to a command centre."),
    ("TD3", "IN-DEMO-550007", "Low-power bus stop arrival sign", "2023-01-12", "A low-power arrival sign for a bus stop that shows bus arrival times and has a battery backup for a power cut."),
    ("TD4", "IN-DEMO-550008", "Bus stop display with battery backup", "2023-05-30", "A bus stop display board with a battery backup that shows bus arrival times from GPS positions during a power cut."),
    ("ES1", "IN-DEMO-550009", "Phone-based science experiments for school students", "2022-02-14", "An app of simple science experiments for students in classes 6 to 8 that works offline on low-cost phones."),
    ("ES2", "IN-DEMO-550010", "Science lessons mapped to the state syllabus", "2022-07-07", "An offline app that maps science experiments for students to the state syllabus for classes 6 to 8."),
    ("ES3", "IN-DEMO-550011", "Low-cost science kit with phone app", "2023-02-20", "A low-cost science kit and phone app of experiments for students in schools, working offline."),
    ("ES4", "IN-DEMO-550012", "Teacher dashboard for science experiments", "2023-04-03", "A dashboard that shows teachers which students in classes 6 to 8 need help with science experiments, working offline on phones."),
]


def mock_certificate(path, sub, number, title, filed, abstract):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    c.saveState(); c.setFillColor(colors.Color(0.85, 0.1, 0.1, alpha=0.18)); c.setFont("Helvetica-Bold", 30)
    c.translate(width / 2, height / 2); c.rotate(40); c.drawCentredString(0, 0, "SAMPLE - FICTIONAL - HACKATHON DEMO ONLY"); c.restoreState()
    c.setFillColor(colors.black); c.setFont("Helvetica-Bold", 16); c.drawString(40, height - 70, "Patent certificate (mock)")
    c.setFont("Helvetica", 10); c.drawString(40, height - 88, "Issued by: Mock patent office (fictional)")
    y = height - 120
    for key, value in [("Patent No.", number), ("Title", title), ("Applicant", sub["company_name"]), ("Status", "Granted"), ("Filing date", filed), ("Abstract", abstract)]:
        c.setFont("Helvetica-Bold", 10); c.drawString(40, y, f"{key}:"); c.setFont("Helvetica", 10)
        words, line = value.split(), ""
        for word in words + [""]:
            if word and len(line) + len(word) < 70:
                line = f"{line} {word}".strip()
            else:
                c.drawString(210, y, line); y -= 15; line = word
        y -= 4
    c.save()

# patent number, certificate file, startup, problem file, card id, mock abstract
PATENTS = [
    ("423341", "ELECTROSPUN NANO- FIBRE MATRIX (STICKER) TECHNOLOGY TO EXTEND SHELF-LIFE OF MANGO.pdf", "AG3", "agriculture", "R-07",
     "An electrospun nano-fibre sticker that extends the shelf life of mango."),
    ("437289", "BOTANICAL FORMULATION COMPRISING BETA ASARONE AND METHODS OF PREPARING THE SAME.pdf", "AG4", "agriculture", "R-07",
     "A botanical formulation containing beta asarone and the methods of preparing it."),
    ("514071", "POLYMERIC NANO COMPOUNDS BASED DISINFECTANT FORMULATION FOR PROLONGED HAND AND SURFACE HYGIENE.pdf", "AP4", "agriculture_pumps", "R-06",
     "A polymeric nano compound disinfectant formulation for long-lasting hand and surface hygiene."),
    ("565174", "A SYSTEM FOR PUBLIC SURVEILLANCE AND AWARENESS.pdf", "PS1", "public_safety", "R-07",
     "A public surveillance system that watches camera video, detects crowding and abandoned bags at bus stands and raises awareness alerts for staff to review."),
    ("506247", "Emergency warning.pdf", "PS5", "public_safety", "R-07",
     "An emergency warning and addressing system that raises alerts and announces warnings in public places such as bus stands, for staff to review."),
    ("381616", "A VEHICLE CONTROL SYSTEM TO IMPROVE ROAD SAFETY USING VANET.pdf", "TR1", "transport", "R-06",
     "A vehicle control system that shares position and warnings between buses over a vehicle ad hoc network and sends alerts to the control room to improve road safety."),
    ("429324", "ANTENNA-BASED VEHICLE COLLISION PREVENTION DEVICE.pdf", "TR5", "transport", "R-06",
     "An antenna-based device fitted in a vehicle that detects nearby vehicles and sends collision alerts, for buses and other vehicles."),
    ("570846", "METHODS AND SYSTEMS FOR ASSISTING RIDER SAFETY WHILE RIDING THE VEHICLE.pdf", "TR6", "transport", "R-06",
     "Methods and systems that assist the safety of a rider of a vehicle with alerts, tracking and a panic button."),
    ("498469", "A SYSTEM TO PROVIDE REAL-TIME CLASSROOM EVENTS IN REMOTE CLASROOMS AND METHOD THEREOF.pdf", "ED1", "education", "R-08",
     "A system that brings classroom events live to remote classrooms so students in schools can learn and read together."),
    ("503399", "METHOD AND SYSTEM FOR AGGREGATING A PLURALITY OF LEARNING TECHNOLOGIES WITH AN E-COMMERCE LAYER.pdf", "ED2", "education", "R-08",
     "A method and system that brings many learning technologies for students together behind one app."),
    ("524607", "A METHOD AND SYSTEM FOR OPTIMAL EMERGENCY COMMUNICATION.pdf", "PW1", "public_safety_women", "R-07",
     "A method and system for emergency communication that sends a help alert with location to a control room within seconds."),
]


def with_owner(source, target, owner):
    """Copies a certificate and replaces the name on its Patentee line by the sample startup (a mock: needs pymupdf)."""
    try:
        import pymupdf
    except ImportError:
        shutil.copyfile(source, target)
        print("pymupdf is not installed: the certificate keeps its original patentee", target)
        return
    doc = pymupdf.open(source)
    page = doc[0]
    words = page.get_text("words")
    label = next(w for w in words if w[4] == "Patentee")
    value = [w for w in words if abs(w[1] - label[1]) < 8 and w[0] > 240]
    bottom = max(w[3] for w in value)
    while True:                                          # a patentee name that goes on to the next line
        more = [w for w in words if 0 < w[1] - bottom < 6 and w[0] > 240]
        if not more or any(w[0] <= 240 and 0 < w[1] - bottom < 6 for w in words):
            break
        value += more
        bottom = max(w[3] for w in more)
    area = pymupdf.Rect(min(w[0] for w in value) - 1, min(w[1] for w in value) - 1, 585, bottom + 1)
    page.add_redact_annot(area, fill=False)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE)
    page.insert_text((area.x0 + 1, min(w[3] for w in value) - 3), owner, fontsize=11, fontname="helv")
    doc.save(target)


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    for key, card_id in NEW_CARDS.items():
        path = HERE / "problems" / f"{key}.json"
        problem = json.loads(path.read_text(encoding="utf-8"))
        if not any("patent_agent" in c.get("check", []) for c in problem["cards"]):
            problem["cards"].append({"id": card_id, **PATENT_CARD})
            write_json(path, problem)
    for key in REQUIRED:
        path = HERE / "problems" / f"{key}.json"
        problem = json.loads(path.read_text(encoding="utf-8"))
        problem["patent_rule"] = "required"
        for i, card in enumerate(problem["cards"]):
            if "patent_agent" in card.get("check", []):
                problem["cards"][i] = {"id": card["id"], **REQUIRED_CARD}
        write_json(path, problem)
    owners = {}
    extra_rows = []
    for sid, number, title, filed, abstract in MOCK:
        folder = HERE / "startups" / sid
        sub = json.loads((folder / "submission.json").read_text(encoding="utf-8"))
        card = {"PW": "R-07", "TD": "R-06", "ES": "R-07"}[sid[:2]]
        sub["answers"][card] = {"claim": f"Granted patent {number}", "claimed_values": {"patent_no": number}, "evidence_files": ["patent_status.pdf"]}
        write_json(folder / "submission.json", sub)
        mock_certificate(folder / "documents" / "patent_status.pdf", sub, number, title, filed, abstract)
        extra_rows.append({"number": number, "title": title, "abstract": abstract, "applicant": sub["company_name"], "status": "Granted",
                           "filing_date": filed, "in_force": "Yes", "renewal_paid": "Yes",
                           "note": "Mock patent for the hackathon (made-up certificate)"})
    for number, cert, sid, _problem, card, abstract in PATENTS:
        folder = HERE / "startups" / sid
        sub_path = folder / "submission.json"
        sub = json.loads(sub_path.read_text(encoding="utf-8"))
        sub["answers"][card] = {"claim": f"Granted patent {number}", "claimed_values": {"patent_no": number},
                                "evidence_files": ["patent_status.pdf"]}
        write_json(sub_path, sub)
        with_owner(CERT / cert, folder / "documents" / "patent_status.pdf", sub["company_name"])
        owners[number] = (sub["company_name"], abstract)
    path = HERE / "registries" / "patents.csv"
    raw = path.read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    table = list(csv.DictReader(io.StringIO(raw)))
    for row in table:
        if row["number"] in owners:
            row["applicant"], row["abstract"] = owners[row["number"]]
            row["in_force"] = row["renewal_paid"] = "Yes"
            row["note"] = "Mock patent for the hackathon (certificate supplied by the team); owner and abstract are mock"
    have = {row["number"] for row in table}
    table += [row for row in extra_rows if row["number"] not in have]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(table[0].keys()), lineterminator=newline)
    writer.writeheader()
    writer.writerows(table)
    path.write_bytes(out.getvalue().encode("utf-8"))
    print("patents attached:", len(owners))


if __name__ == "__main__":
    main()
