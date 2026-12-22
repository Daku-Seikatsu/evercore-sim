// Original reference adapter. Unity Editor validation is required by integrators.
using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

public sealed class EvercoreHostClient : MonoBehaviour
{
    public int Port = 8766;
    private string token;
    public void Configure(string hostToken) {
        if (string.IsNullOrEmpty(hostToken) || hostToken.Length < 32 || hostToken.Length > 256 ||
            !System.Text.RegularExpressions.Regex.IsMatch(hostToken, @"\A[A-Za-z0-9]+\z"))
            throw new ArgumentException("Invalid host token");
        token = hostToken;
    }
    public IEnumerator Query(string json, Action<string> done, Action<string> error) {
        return Send("/v1/query", json, done, error);
    }
    public IEnumerator Command(string envelopeJson, Action<string> done, Action<string> error) {
        return Send("/v1/command", envelopeJson, done, error);
    }
    public IEnumerator QueryStatus(Action<string> done, Action<string> error) {
        return Query("{\"op\":\"status\"}", done, error);
    }
    public IEnumerator Advance(long revision, int days, Action<string> done, Action<string> error) {
        if (revision < 1 || days < 1 || days > 20) throw new ArgumentOutOfRangeException("Invalid revision or days");
        return Command("{\"revision\":" + revision.ToString(System.Globalization.CultureInfo.InvariantCulture)
            + ",\"command\":{\"op\":\"advance\",\"days\":" + days.ToString(System.Globalization.CultureInfo.InvariantCulture) + "}}", done, error);
    }
    private IEnumerator Send(string path, string json, Action<string> done, Action<string> error) {
        if (Port < 1 || Port > 65535 || string.IsNullOrEmpty(token)) {
            error?.Invoke("Invalid host configuration"); yield break;
        }
        if (string.IsNullOrEmpty(json)) { error?.Invoke("Empty request"); yield break; }
        byte[] bytes = Encoding.UTF8.GetBytes(json);
        if (bytes.Length == 0 || bytes.Length > 8192) { error?.Invoke("Request too large"); yield break; }
        using (var req = new UnityWebRequest("http://127.0.0.1:" + Port + path, "POST")) {
            req.uploadHandler = new UploadHandlerRaw(bytes);
            req.downloadHandler = new DownloadHandlerBuffer();
            req.timeout = 10;
            req.redirectLimit = 0;
            req.SetRequestHeader("Content-Type", "application/json");
            req.SetRequestHeader("Authorization", "Bearer " + token);
            yield return req.SendWebRequest();
            if (req.result != UnityWebRequest.Result.Success || req.downloadedBytes > 16*1024*1024) {
                error?.Invoke("EVERCORE request failed: " + req.responseCode); yield break;
            }
            done?.Invoke(req.downloadHandler.text);
        }
    }
}
