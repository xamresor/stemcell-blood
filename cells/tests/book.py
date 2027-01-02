"""A contact book for pipeline-tracker, the same every time. Invented people. From race/ask.py."""
import json, random, time
TODAY = "2026-09-10"

def make_book(book):
    r = random.Random(7); day = lambda ago: time.strftime("%Y-%m-%d", time.gmtime(1788998400 + 86400 - ago * 86400))   # ago days before TODAY
    first, last = "Anna Jānis Māra Bo Елена Pēteris Ilze Megan Oskars Līga".split(), "Bērziņš Li Kalniņa Baum Moritz Ozols Иванова Berg Liepa Krūmiņš".split()
    w = lambda p, x: (p.parent.mkdir(parents=True, exist_ok=True), p.write_text(json.dumps(x, ensure_ascii=False)))
    for i in range(40): w(book / f"company/co_{i}.json", {"id": f"co_{i}", "name": f"Firm {i}", "status": "client", "created": day(300), "updated": day(300)})
    for i in range(200):
        p = {"id": f"p_{i}", "first_name": r.choice(first), "last_name": f"{r.choice(last)} {i}", "emails": [f"p{i}@example.org"], "phones": [], "skills": ["sql", "sales"], "tags": [], "status": r.choice(["active"] * 5 + ["do_not_contact"]),
             "gdpr": {"legal_basis": "legitimate_interest", "source_of_data": "owner_note", "outcome_status": "active", "last_contact_date": day(r.randrange(200)), "delete_after": "2029-01-01"}, "created": day(200), "updated": day(200)}
        if r.random() < .7: p["current_title"] = r.choice(["Founder", "Buyer", "HR"])
        if r.random() < .6: p["current_company_id"] = f"co_{r.randrange(40)}"
        if p["status"] != "active": p["gdpr"]["do_not_contact"] = True
        w(book / f"person/p_{i}.json", p)
    for i in range(60): w(book / f"assignment/as_{i}.json", {"id": f"as_{i}", "ref": f"R{i}", "role_title": f"Workshop {i}", "client_company_id": f"co_{i % 40}", "client_contact_ids": [], "engagement_type": "training", "status": "open", "target_company_ids": [], "opened": day(60)})
    cands = []
    for i in range(150):
        c = {"id": f"cd_{i}", "person_id": f"p_{r.randrange(200)}", "assignment_id": f"as_{r.randrange(60)}", "role_on_mandate": "candidate", "stage": r.choice(["Sourced", "Contacted", "Interview", "Offer", "Placed"]), "created": day(90), "updated": day(r.randrange(60))}
        if r.random() < .4: c["next_action_date"] = day(r.randrange(-12, 12))
        if r.random() < .7: c["last_activity_at"] = day(r.randrange(60)) + "T12:00:00Z"
        if r.random() < .1: c["disqualify_reason"] = "price"
        cands.append(c)
    w(book / "candidacies.json", cands)
    acts = [{"id": f"act_{i}", "type": "note", "body": r.choice(["send the  proposal deck", "piezvanīt par līgumu", "ping about the dates\nand the room", "garš teksts " * 30]), "date": day(20) + "T12:00:00Z",
        "parent_type": r.choice(["person", "candidacy", "assignment", "company"]), "parent_id": "", "follow_up_date": day(r.randrange(-12, 25)), "done": r.random() < .4} for i in range(200)]
    for a in acts: a["parent_id"] = {"person": f"p_{r.randrange(200)}", "candidacy": f"cd_{r.randrange(150)}", "assignment": f"as_{r.randrange(60)}", "company": f"co_{r.randrange(45)}"}[a["parent_type"]]
    w(book / "activities.json", acts)
