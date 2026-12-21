"""Small typed Python client for the versioned native host API."""
import http.client,json
from .scenario import integer
from .journal import MAX_COMMAND

class HostClient:
    def __init__(self,token,port=8766,timeout=10):
        if not isinstance(token,str) or not 32<=len(token)<=256 or not token.isascii() or not token.isalnum():raise ValueError("Invalid host token")
        self.token=token;self.port=integer(port,1,65535,"port");self.timeout=integer(timeout,1,60,"timeout")
    def _request(self,path,body=None):
        raw=None if body is None else json.dumps(body,ensure_ascii=True,allow_nan=False).encode()
        if raw is not None and len(raw)>MAX_COMMAND:raise ValueError("Request too large")
        conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=self.timeout)
        try:
            conn.request("GET" if body is None else "POST",path,body=raw,headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json"})
            with conn.getresponse() as response:
                data=response.read(16*1024*1024+1)
                if len(data)>16*1024*1024:raise ValueError("Response too large")
                if response.status!=200:raise ValueError(f"Host request rejected ({response.status})")
                value=json.loads(data)
                if not isinstance(value,dict) or value.get("version")!=1:raise ValueError("Unsupported API version")
                return value
        finally:conn.close()
    def health(self):return self._request("/v1/health")
    def query(self,op,**fields):return self._request("/v1/query",{"op":op,**fields})
    def command(self,revision,op,**fields):
        return self._request("/v1/command",{"revision":revision,"command":{"op":op,**fields}})
