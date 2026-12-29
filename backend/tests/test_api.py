TEXT = ("Sehr geehrte Damen und Herren, wir benötigen eine neue Website und bitten um ein "
        "Angebot. Budget: 5.000 bis 8.000 Euro, fertig bis Ende März.\n"
        "Mit freundlichen Grüßen\nAnna Berger\nBerger Immobilien GmbH\nanna@beispiel.de")


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_full_flow_create_approve_lead_audit(client):
    r = client.post("/api/enquiries", json={"text": TEXT, "received_at": "2027-01-15"})
    assert r.status_code == 201
    enquiry = r.json()
    assert enquiry["status"] == "pending"
    assert enquiry["extraction"]["service"] == "website"
    assert enquiry["extraction"]["budget_eur"] == 8000
    assert enquiry["guardrail_violations"] == []
    assert "Ihre Anfrage" in enquiry["draft_text"]

    # No CRM lead before human approval.
    assert client.get("/api/leads").json()["leads"] == []

    r = client.post(f"/api/enquiries/{enquiry['id']}/approve")
    assert r.status_code == 200
    assert r.json()["status"] == "approved"
    assert r.json()["lead_id"] is not None

    leads = client.get("/api/leads").json()["leads"]
    assert len(leads) == 1
    assert leads[0]["company"] == "Berger Immobilien GmbH"
    assert leads[0]["status"] == "new"

    r = client.post(f"/api/leads/{leads[0]['id']}/status", json={"status": "qualified"})
    assert r.status_code == 200
    assert r.json()["status"] == "qualified"

    actions = [a["action"] for a in client.get("/api/audit").json()["audit"]]
    assert "enquiry.created" in actions
    assert "enquiry.approved" in actions
    assert "mcp.crm.create_lead" in actions


def test_double_approve_conflict(client):
    enquiry = client.post("/api/enquiries", json={"text": TEXT}).json()
    assert client.post(f"/api/enquiries/{enquiry['id']}/approve").status_code == 200
    assert client.post(f"/api/enquiries/{enquiry['id']}/approve").status_code == 409


def test_mcp_endpoint_denies_write_without_token(client):
    enquiry = client.post("/api/enquiries", json={"text": TEXT}).json()
    r = client.post("/api/mcp", json={
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "crm.create_lead", "arguments": {
            "approval_token": "forged-token-that-is-long-enough",
            "enquiry_id": enquiry["id"], "title": "Injected lead"}}})
    assert r.status_code == 200
    assert r.json()["result"]["isError"] is True
    assert client.get("/api/leads").json()["leads"] == []


def test_edit_draft_rechecks_guardrail(client):
    enquiry = client.post("/api/enquiries", json={"text": TEXT}).json()
    r = client.patch(f"/api/enquiries/{enquiry['id']}",
                     json={"draft_text": "Wir machen Ihnen einen Festpreis von 999 Euro."})
    assert r.status_code == 200
    violations = r.json()["guardrail_violations"]
    assert any(v.startswith("invented_money_amount") for v in violations)
    assert any(v.startswith("forbidden_promise") for v in violations)


def test_samples_endpoint_labels_synthetic(client):
    r = client.get("/api/samples")
    assert r.status_code == 200
    assert len(r.json()["samples"]) == 20
    assert "Synthetic" in r.json()["note"]
