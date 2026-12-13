import requests
from app.banks import get_bank
from app.config import get_settings

class PaymentGateway:
    def get_banks(self):
        raise NotImplementedError

    def resolve_account(self):
        raise NotImplementedError

class PaystackGateway(PaymentGateway):
    def __init__(self, **kwargs):
        self.gateway_provider = "Paystack"
        self.gateway_name = kwargs.get("gateway_name")
        self.api_secret = kwargs.get("api_secret")

    def get_url(self, path=""):
        return f"https://api.paystack.co/{path}"

    def get_headers(self):
        return {
            "Authorization": f"Bearer {self.api_secret}"
        }
    
    def api_call(self, url, req_method="get", params={}):
        func = getattr(requests, req_method)
        headers = self.get_headers()
        kwargs = {"headers": headers, "timeout": 60}
        if req_method == "get":
            kwargs["params"] = params
        elif req_method == "put":
            kwargs["data"] = params
        elif req_method == "post":
            kwargs["json"] = params
        
        res = func(url, **kwargs)
        res.raise_for_status()
        return res.json()

    def get_banks(self):
        url = self.get_url("bank")
        res = self.api_call(url)
        return res

    def resolve_account(self, bank_code, account_number):
        url = self.get_url("bank/resolve")
        params = {
            "bank_code": bank_code,
            "account_number": account_number
        }
        res = self.api_call(url, params=params)
        return res.get("data")

def get_payment_gateway():
    settings = get_settings()
    gateway = PaystackGateway(
        api_secret = settings.paystack_secret_key
    )
    return gateway

def resolve_account(bank_name, account_number):
    payment_gateway = get_payment_gateway()
    bank_data = get_bank(bank_name)
    account_data = payment_gateway.resolve_account(
        bank_data.code,
        account_number
    )
    return account_data