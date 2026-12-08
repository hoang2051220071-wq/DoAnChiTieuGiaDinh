import json, os
from datetime import date
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.mail import EmailMessage
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from .models import KhoanChi,KhoanThu,ViGiaDinh,DanhMucRieng,LoNhapGiaoDich,TaiLieuRAG,DoanTaiLieu
from .wallets import new_wallet
from .provider import tool_plan
from .v4_ai import chat_answer,index_document,vector_matches
from .tasks import embed_document,prepare_import
from .imports import parse_file

class V5Tests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.a=U.objects.create_user("a",password="pass1234")
        self.b=U.objects.create_user("b",password="pass1234")
        self.c=U.objects.create_user("c",password="pass1234")
        self.wa=new_wallet(self.a,"A")
        self.wa.thanh_vien.add(self.b)
        self.wb=new_wallet(self.c,"B")
        self.api=APIClient();self.api.force_login(self.a)
        self.client.force_login(self.a)
        self.payload={"loai":"chi","mo_ta":"Mua sữa","so_tien":12345,"ngay":"2026-12-08","danh_muc":"an_uong"}
    def api_url(self,kind="api_transactions",*args):
        return reverse(kind,args=(self.wa.pk,*args))
    def test_api_crud_scope(self):
        r=self.api.post(self.api_url(),self.payload,format="json");self.assertEqual(r.status_code,201,r.data)
        pk=r.data["id"];url=self.api_url("api_transaction","chi",pk)
        self.assertEqual(self.api.get(url).data["so_tien"],12345)
        self.api.force_login(self.b)
        self.assertEqual(self.api.put(url,self.payload,format="json").status_code,403)
        self.assertEqual(self.api.delete(url).status_code,403)
        self.api.force_login(self.c)
        self.assertEqual(self.api.get(url).status_code,404)
        self.assertEqual(self.api.post(self.api_url(),self.payload,format="json").status_code,404)
        self.api.force_login(self.a)
        self.assertEqual(self.api.put(url,dict(self.payload,so_tien=222),format="json").status_code,200)
        self.assertEqual(KhoanChi.objects.get(pk=pk).so_tien,222)
        self.assertEqual(self.api.delete(url).status_code,204)
    def test_api_csrf(self):
        client=APIClient(enforce_csrf_checks=True);client.force_login(self.a)
        self.assertEqual(client.post(self.api_url(),self.payload,format="json").status_code,403)
    def test_cross_wallet_category(self):
        c=DanhMucRieng.objects.create(vi=self.wb,ten="Secret",ten_chuan="secret",loai="chi")
        r=self.api.post(self.api_url(),dict(self.payload,danh_muc=f"r:{c.pk}"),format="json")
        self.assertEqual(r.status_code,400)
    def test_summary(self):
        self.api.post(self.api_url(),self.payload,format="json")
        KhoanChi.objects.create(vi=self.wb,nguoi_tao=self.c,mo_ta="secret",so_tien=99999999,ngay_chi=date(2026,12,8))
        url=self.api_url("api_summary")+"?from=2026-12-01&to=2026-12-31"
        self.assertEqual(self.api.get(url).data["tong_chi"],12345)
    def test_chat_history_private(self):
        url=self.api_url("api_chat");thread=self.api.post(url,{},format="json").data["id"]
        msg=self.api_url("api_messages",thread)
        self.assertEqual(self.api.post(msg,{"cau_hoi":"Tổng chi tháng 12/2026"},format="json").status_code,201)
        self.assertEqual(len(self.api.get(msg).data),2)
        self.api.force_login(self.b)
        self.assertEqual(self.api.get(msg).status_code,404)
    def test_function_call_valid(self):
        plan={"op":"sum","category":"all","start":"2026-12-01","end":"2026-12-31"}
        fake={"choices":[{"message":{"tool_calls":[{"function":{"name":"query_wallet_summary","arguments":json.dumps(plan)}}]}}]}
        with patch("expenses.provider.request_json",return_value=fake) as call:
            self.assertEqual(tool_plan("tổng chi",date(2026,12,8)),plan)
            self.assertTrue(call.call_args.args[1]["tools"][0]["function"]["strict"])
    def test_function_call_reject_malicious(self):
        plan={"op":"sum","category":"all","start":"2026-12-01","end":"2026-12-31","wallet_id":self.wb.pk}
        fake={"choices":[{"message":{"tool_calls":[{"function":{"name":"query_wallet_summary","arguments":json.dumps(plan)}}]}}]}
        with patch("expenses.provider.request_json",return_value=fake),self.assertRaises(ValueError):
            tool_plan("tổng chi",date(2026,12,8))
    def test_provider_timeout_fallback(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":"fake"}),patch("expenses.provider.request_json",side_effect=TimeoutError):
            result,mode=chat_answer(self.wa,"Tổng chi tháng 12/2026",allow_llm=True)
        self.assertEqual(mode,"local");self.assertIn("Chưa có dữ liệu",result)
    @override_settings(RAG_EMBEDDING_ENABLED=True)
    def test_embeddings_only_approved(self):
        doc=TaiLieuRAG.objects.create(tieu_de="Budget",nguon="Demo",noi_dung="Lap ngan sach",duyet=True)
        index_document(doc)
        secret=TaiLieuRAG.objects.create(tieu_de="Hidden",nguon="Hidden",noi_dung="secret",duyet=False)
        index_document(secret)
        vector=[1.0]+[0.0]*1535
        with patch.dict(os.environ,{"OPENAI_API_KEY":"fake"}),patch("expenses.tasks.embed",return_value=vector):
            result=embed_document.apply(args=[doc.pk],throw=True).get()
            self.assertEqual(result["chunks"],1)
            self.assertEqual(embed_document.apply(args=[secret.pk],throw=True).get()["chunks"],0)
        with patch("expenses.provider.embed",return_value=vector):
            matches=vector_matches("budget")
        self.assertEqual(len(matches),1);self.assertEqual(matches[0][0].tai_lieu_id,doc.pk)
    def upload(self,data):
        with self.captureOnCommitCallbacks(execute=True):
            r=self.client.post(reverse("import_upload",args=[self.wa.pk]),{"file":SimpleUploadedFile("test.csv",data.encode("utf-8"))})
        self.assertEqual(r.status_code,302)
        return LoNhapGiaoDich.objects.latest("pk")
    def test_import_preview_confirm_once(self):
        b=self.upload("loai,mo_ta,so_tien,ngay,danh_muc\nchi,Mua sua,50000,2026-12-08,an_uong\nthu,Luong,100000,2026-12-08,luong")
        self.assertEqual(b.trang_thai,"ready")
        self.assertFalse(KhoanChi.objects.exists())
        url=reverse("import_confirm",args=[self.wa.pk,b.pk])
        self.client.force_login(self.b)
        self.assertEqual(self.client.post(url,{"category_2":"an_uong","category_3":"luong"}).status_code,404)
        self.client.force_login(self.a)
        self.assertEqual(self.client.post(url,{"category_2":"an_uong","category_3":"luong"}).status_code,302)
        self.assertEqual(KhoanChi.objects.count(),1);self.assertEqual(KhoanThu.objects.count(),1)
        self.assertEqual(self.client.post(url,{"category_2":"an_uong","category_3":"luong"}).status_code,409)
    def test_invalid_import_never_writes(self):
        b=self.upload("loai,mo_ta,so_tien,ngay,danh_muc\nchi,Mua sua,-50000,2026-12-08,an_uong")
        self.assertTrue(b.rows[0]["error"])
        self.client.post(reverse("import_confirm",args=[self.wa.pk,b.pk]),{"category_2":"an_uong"})
        self.assertFalse(KhoanChi.objects.exists())
    def test_xlsx_parse(self):
        from openpyxl import Workbook
        from io import BytesIO
        wb=Workbook();wb.active.append(["loai","mo_ta","so_tien","ngay","danh_muc"])
        wb.active.append(["thu","Luong",1000,date(2026,12,8),"luong"])
        b=BytesIO();wb.save(b)
        rows=parse_file(SimpleUploadedFile("test.xlsx",b.getvalue()))
        self.assertEqual(rows[0]["ngay"],"2026-12-08")
    def test_worker_after_leave(self):
        b=LoNhapGiaoDich.objects.create(vi=self.wa,user=self.b,rows=[{"line":2}])
        self.wa.thanh_vien.remove(self.b)
        prepare_import.apply(args=[b.pk],throw=True).get()
        b.refresh_from_db();self.assertEqual(b.trang_thai,"failed");self.assertEqual(b.rows,[])
    def test_email_http_mock(self):
        from expenses.email_backend import ResendBackend
        with patch.dict(os.environ,{"RESEND_API_KEY":"fake"}),patch("expenses.email_backend.urllib.request.urlopen") as call:
            call.return_value.__enter__.return_value.read.return_value=b'{"id":"fake-id"}'
            self.assertEqual(ResendBackend().send_messages([EmailMessage("Reset","Test","from@example.com",["to@example.com"])]),1)
    def test_tool_top_expenses_wallet_scope(self):
        from expenses.provider import run_tool
        KhoanChi.objects.create(vi=self.wa,nguoi_tao=self.a,mo_ta="Visible",so_tien=100,ngay_chi=date(2026,12,8))
        KhoanChi.objects.create(vi=self.wb,nguoi_tao=self.c,mo_ta="Private",so_tien=99999999,ngay_chi=date(2026,12,8))
        args={"start":"2026-12-01","end":"2026-12-31","limit":5}
        fake={"choices":[{"message":{"tool_calls":[{"function":{"name":"top_expenses","arguments":json.dumps(args)}}]}}]}
        with patch("expenses.provider.request_json",return_value=fake):
            p=tool_plan("Top 5 chi",date(2026,12,8))
            result=run_tool(self.wa,p,{})
            self.assertIn("Visible",result);self.assertNotIn("Private",result)
    def test_invitation_history(self):
        from .models import LoiMoiVi
        self.client.post(reverse("generate_invite"))
        first=LoiMoiVi.objects.get(vi=self.wa)
        self.client.post(reverse("generate_invite"))
        first.refresh_from_db()
        self.assertIsNotNone(first.thu_hoi_luc);self.assertEqual(LoiMoiVi.objects.filter(vi=self.wa,thu_hoi_luc__isnull=True).count(),1)
    def test_health(self):
        self.assertEqual(self.client.get("/healthz/").json(),{"status":"ok"})
