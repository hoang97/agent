"""Bản aiops chạy trên hạ tầng giả của tests/fakes.py, có sẵn tenant team-paas để chụp ảnh cho docs/USER-GUIDE.md.

Không gọi mạng hay LLM thật: connector chạy trên fakes.Infra, LLM là bản heuristic kèm câu trả lời viết sẵn.
Chạy trong image, dữ liệu ở một thư mục trống (mỗi lần chạy nạp lại từ đầu):

  docker run --rm -p 127.0.0.1:8001:8000 -v "$PWD":/src -v "$DEMO":/demo -w /src -e HOME=/tmp -e PYTHONPATH=/src:/src/tests \
    aiops:local sh -c 'pip install --user -q -r requirements-dev.txt && python scripts/demo_server.py /demo'

Mọi tài khoản dùng mật khẩu DEMO_PASSWORD bên dưới.
"""
import json
import re
import sys
from pathlib import Path

import fakes
from aiops.config import settings

DEMO_PASSWORD = "demo-password-123"
DATA = Path(sys.argv[1] if len(sys.argv) > 1 else "/demo")
DATA.mkdir(parents=True, exist_ok=True)
settings.configure(data_dir=DATA, admin_password=DEMO_PASSWORD, demo_password=DEMO_PASSWORD, scheduler_enabled=False,
                   llm_provider="heuristic", anthropic_key="")

import uvicorn  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from aiops import api, connections, db, llm, net, proxy  # noqa: E402
from aiops.connectors import kubectl, sql  # noqa: E402

infra = fakes.Infra()
net.resolve = fakes.resolve
net.transport_override = infra.transport
sql._open = fakes.sqlite_open(DATA / "shop.db")
kubectl.runner = fakes.kubectl_runner(infra)
proxy.reset()

infra.deployments = {"default": {"web": 3, "api": 2}, "payments": {"checkout": 4, "ledger": 2}}
infra.am_alerts[:] = [
    {"labels": {"alertname": "HighCPU", "severity": "warning", "namespace": "payments", "deployment": "checkout"}, "status": {"state": "active"},
     "startsAt": "2026-12-01T07:40:00Z", "fingerprint": "f1", "annotations": {"summary": "CPU của checkout trên 90% trong 10 phút"}},
    {"labels": {"alertname": "HighLatency", "severity": "warning", "namespace": "payments", "deployment": "checkout"}, "status": {"state": "active"},
     "startsAt": "2026-12-01T07:42:00Z", "fingerprint": "f2", "annotations": {"summary": "p95 của /pay trên 2 giây"}},
    {"labels": {"alertname": "PodCrashLooping", "severity": "critical", "namespace": "default", "pod": "web-0"}, "status": {"state": "active"},
     "startsAt": "2026-12-01T07:55:00Z", "fingerprint": "f3", "annotations": {"summary": "web-0 khởi động lại 6 lần trong 15 phút"}},
]

# (mẫu câu hỏi, câu trả lời): bước gọi công cụ vẫn theo kế hoạch heuristic, chỉ thay lời đáp cuối.
ANSWERS = [
    (r"pod.*payments", "Namespace `payments` có 6 pod, tất cả đang **Running** và sẵn sàng:\n\n"
                       "| Deployment | Pod | Restart |\n|---|---|---|\n| checkout | 4 | 0 |\n| ledger | 2 | 0 |\n\n"
                       "Không có pod nào restart gần đây."),
    (r"scale", "Tôi đã gửi lệnh `scale deployment/checkout --replicas=6 -n payments`. Đây là môi trường **prod** nên lệnh cần "
               "người có vai trò approver:prod duyệt; sau khi được duyệt tôi sẽ kiểm tra lại số pod sẵn sàng."),
    (r"cảnh báo", "Alertmanager `am` đang có 3 cảnh báo bắn:\n\n"
                  "| Cảnh báo | Mức | Đối tượng |\n|---|---|---|\n| HighCPU | warning | payments/checkout |\n"
                  "| HighLatency | warning | payments/checkout |\n| PodCrashLooping | critical | default/web-0 |\n\n"
                  "Hai cảnh báo của checkout đã được gom thành một sự cố; web-0 là sự cố riêng. Mở tab **Sự cố** để xem diễn biến."),
    (r"nhớ rằng", "Đã ghi nhận. Luồng học sẽ đưa thông tin này thành tri thức của team-paas sau khi tenant admin duyệt."),
]


class DemoProvider(llm.HeuristicProvider):
    name = "demo"

    def run_agent(self, task, context, tools, call_tool, history=None, on_text=None, cancelled=None, turn_context=""):
        out = super().run_agent(task, context, tools, call_tool, history=history, cancelled=cancelled, turn_context=turn_context)
        for pattern, answer in ANSWERS:
            if re.search(pattern, task, re.I):
                out["answer"] = answer
                break
        if on_text:
            for chunk in re.findall(r"\S+\s*", out["answer"]):
                on_text(chunk)
        return out


    def incident_report(self, data, tools):
        if not any(a.get("alertname") == "HighCPU" for a in data.get("alerts", [])):
            return super().incident_report(data, tools)
        return llm.check_report({
            "symptom": "checkout ở payments chậm, CPU trên 90%", "confidence": 0.7, "stop": "weakness", "next_question": "",
            "evidence": ["4/4 pod checkout Running, CPU mỗi pod 0,93 core trên giới hạn 1 core",
                         "rate(http_requests_total{job=\"checkout\"}[5m]) tăng gấp 2,4 lần từ 14:30", "HPA checkout đang ở maxReplicas"],
            "whys": [{"question": "Tại sao /pay chậm?", "answer": "Các pod checkout dùng gần hết CPU nên xử lý request chậm lại.", "refs": ["CB", "S1"], "weakness": False},
                     {"question": "Tại sao CPU cao?", "answer": "Lượng request tăng gấp 2,4 lần từ 14:30 mà số pod không tăng theo.", "refs": ["S2"], "weakness": False},
                     {"question": "Tại sao số pod không tăng?", "answer": "HPA của checkout đã chạm maxReplicas=4, đặt từ trước đợt tăng tải theo mùa.",
                      "refs": ["S3"], "weakness": True}],
            "factors": [{"type": "detect", "text": "Chưa có cảnh báo khi HPA chạm trần, chỉ biết khi CPU đã cao.", "refs": []}],
            "root_cause": "Tải tăng theo mùa vượt số pod mà HPA được phép tạo (maxReplicas=4), nên checkout thiếu CPU và chậm.",
            "actions": [{"tool": "k8s.kubectl_write", "args_json": json.dumps({"command": "scale deployment/checkout --replicas=6 -n payments"}),
                         "why": "Thêm pod để giảm tải CPU trong lúc chờ nâng maxReplicas của HPA.", "kind": "mitigate"}],
        }, tools)

    def incident_summary(self, data):
        inc = data["incident"]
        if "HighCPU" not in inc["title"]:
            return super().incident_summary(data)
        return {"summary": "checkout ở payments chậm từ 14:40 vì tải tăng vượt số pod HPA cho phép. aiops đề xuất scale lên 6 pod, đang chờ duyệt.",
                "human_tasks": ["Nâng maxReplicas của HPA checkout trong repo cấu hình"]}


class User:
    def __init__(self, client: TestClient, name: str, tenant: str = "team-paas"):
        self.c = client
        r = client.post("/api/auth/login", json={"username": name, "password": DEMO_PASSWORD})
        r.raise_for_status()
        self.cookie = r.cookies["aiops_session"]
        client.cookies.clear()
        me = self.call("GET", "/api/me", tenant=False).json()
        self.tenant = next((t["id"] for t in me["tenants"] if t["name"] == tenant), None)

    def call(self, method, path, tenant=True, **kw):
        self.c.cookies.clear()
        self.c.cookies.set("aiops_session", self.cookie)
        r = self.c.request(method, path, headers={"X-Tenant-Id": self.tenant} if tenant else {}, **kw)
        self.c.cookies.clear()
        if r.status_code >= 400:
            raise RuntimeError(f"{method} {path}: {r.status_code} {r.text}")
        return r

    def chat(self, message, env="dev", conversation_id=None):
        r = self.call("POST", "/api/chat", json={"message": message, "env": env, "conversation_id": conversation_id})
        events = [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: ")]
        return next((e.get("conversation_id") for e in events if e.get("conversation_id")), None)


RUNBOOK = """# Runbook: checkout chậm hoặc CPU cao

## Triệu chứng
Cảnh báo HighCPU hoặc HighLatency trên deployment checkout ở namespace payments.

## Kiểm tra
1. Xem pod và số restart: `kubectl get pods -n payments`.
2. Xem tốc độ request: `rate(http_requests_total{job="checkout"}[5m])` trên Prometheus.
3. Tìm lỗi trong log 15 phút gần nhất ở index `logs-*`.

## Xử lý
- Tải tăng theo mùa: scale checkout lên 6 replica, theo dõi p95 trong 10 phút.
- Sau khi deploy mới mà lỗi tăng: rollout undo về bản trước.
"""


def seed(client: TestClient) -> None:
    admin = User(client, "admin", tenant="team-platform")
    paas = admin.call("POST", "/api/admin/tenants", tenant=False, json={"name": "team-paas"}).json()
    admin.call("POST", "/api/admin/tenants", tenant=False, json={"name": "team-iaas"})
    for name, roles in (("paas-lead", ["member", "tenant_admin"]), ("paas-dev", ["member"]), ("paas-oncall", ["member", "approver:prod"])):
        admin.call("POST", "/api/admin/users", tenant=False, json={"username": name, "password": DEMO_PASSWORD, "tenant_id": paas["id"], "roles": roles})
    lead, dev = User(client, "paas-lead"), User(client, "paas-dev")

    with db.session() as conn:
        uid = conn.execute("SELECT id FROM app_user WHERE username='paas-lead'").fetchone()["id"]
        extra = [("prom", "prometheus", {"url": "https://prom.test"}, {"token": fakes.PROM_TOKEN}),
                 ("am", "alertmanager", {"url": "https://am.test", "username": "am"}, {"password": "pw"})]
        for name, template, params, secrets in [*fakes.CONNECTIONS, *extra]:
            row = connections.create(conn, paas["id"], uid, is_admin=True, is_org_admin=False, template=template, name=name, scope="tenant",
                                     envs=["dev", "staging", "prod"], roles=["member"], params=params, secrets=secrets, enable_all=True)
            if template == "k8s":
                connections.set_internal(conn, row, secrets={f"_sa_{p}": t for p, t in fakes.SA_TOKENS.items()})

    lead.call("POST", "/api/knowledge/sources", json={"title": "Runbook checkout", "content": RUNBOOK, "activate": True})
    lead.call("POST", "/api/ku", json={"kind": "rule", "title": "Không restart ledger giờ đối soát",
                                       "content": "Không restart deployment ledger trong 23:00–01:00, giờ đối soát cuối ngày.",
                                       "applies_when": "khi định restart hoặc scale ledger", "entities": ["ledger", "payments"], "activate": True})
    lead.call("POST", "/api/ku", json={"kind": "fact", "title": "checkout gọi ledger qua gRPC",
                                       "content": "checkout gọi ledger qua gRPC cổng 9090; ledger chậm thì p95 của /pay tăng theo.",
                                       "entities": ["checkout", "ledger"], "activate": True})

    for kind, title, content, entities in (
            ("procedure", "Rollback checkout sau deploy lỗi", "Lỗi 5xx tăng ngay sau deploy checkout: rollout undo deployment/checkout -n payments rồi theo dõi 10 phút.", ["checkout", "payments"]),
            ("lesson", "HPA của checkout chạm trần", "Khi CPU cao kéo dài, kiểm tra HPA checkout trước: maxReplicas=6 nên scale tay vượt 6 sẽ bị HPA kéo về.", ["checkout", "hpa"]),
            ("fact", "ledger dùng Postgres pg-ledger", "ledger ghi vào cụm Postgres pg-ledger ở namespace payments, bản sao đọc là pg-ledger-ro.", ["ledger", "pg-ledger", "payments"]),
            ("rule", "Scale prod phải báo kênh on-call", "Mọi thay đổi số replica ở prod phải nhắn kênh on-call của team-paas trước khi chạy.", ["payments", "checkout"])):
        lead.call("POST", "/api/ku", json={"kind": kind, "title": title, "content": content, "entities": entities, "activate": True})

    dev.chat("Liệt kê pod trong namespace payments")
    dev.chat("nhớ rằng namespace payments dùng chung Postgres với môi trường QA")
    dev.chat("scale deployment checkout lên 6 replica trong namespace payments", env="prod")
    lead.call("POST", "/api/learning/run")
    lead.chat("Xem các cảnh báo đang kích hoạt")

    lead.call("PUT", "/api/alert-settings", json={"enabled": True, "sources": ["am"], "investigate": True})
    lead.call("POST", "/api/alert-settings/poll")
    for inc in lead.call("GET", "/api/incidents").json()["items"]:
        if "payments" in inc["title"]:
            lead.call("POST", f"/api/incidents/{inc['id']}/investigate")
    lead.call("POST", "/api/compile")


if __name__ == "__main__":
    llm.set_provider(DemoProvider())
    with TestClient(api.app) as c:
        seed(c)
    print(f"demo sẵn sàng; mật khẩu: {DEMO_PASSWORD}", flush=True)
    uvicorn.run(api.app, host="0.0.0.0", port=8000)
