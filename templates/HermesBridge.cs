// HermesBridge.cs — Place in Assets/Editor/
// HTTP bridge allowing Hermes/ToolCase to control the Unity Editor live.
//
// Start: HermesBridge > Start Server (Window menu)
// Port: 9876 (configurable)
//
// Security model:
//   - listens on localhost only and rejects non-loopback clients / foreign Host headers
//   - every request needs the session header  X-Hermes-Bridge-Token
//   - on Start two random session tokens are written to <project>/Library/HermesBridge.token
//       read=<token>   → GET endpoints only
//       write=<token>  → GET + mutating endpoints
//     and the file is restricted to the current user (icacls on Windows, chmod 600 elsewhere)
//   - wrong/missing token → 401, read token on a write endpoint → 403,
//     wrong HTTP method → 405, invalid body → 400, oversized body → 413
//   - file names and folders are validated and must resolve inside Assets/
//
// Endpoints:
//   GET   /ping              → health check                       (read)
//   GET   /scene/hierarchy   → full scene tree with components    (read)
//   GET   /scene/active      → active scene name + path           (read)
//   GET   /gameobject?name=X → find game object by name           (read)
//   GET   /gameobject?path=X → find by hierarchy path             (read)
//   POST  /gameobject/create → create new game object             (write)
//   POST  /component/add     → add component to game object       (write)
//   PATCH /property/set      → set component property value       (write)
//   GET   /console           → read recent console messages       (read)
//   POST  /compile           → trigger script recompilation       (write)
//   POST  /menu/click        → execute a menu item by path        (write)
//   GET   /assets/list       → list assets in a folder            (read)
//   POST  /asset/create      → create script/material/prefab      (write)
//   GET   /project/info      → project metadata                   (read)

#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using UnityEditor;
using UnityEngine;

[Serializable]
public class BridgeRequest
{
    public string action;
    public string path;
    public string name;
    public string type;
    public string value;
    public string component;
    public string template;
    public string folder;
    public string menuPath;
    public Dictionary<string, string> properties;
}

[Serializable]
public class BridgeResponse
{
    public bool success;
    public string error;
    public object data;
    public long timestamp;
}

public static class HermesBridge
{
    private static HttpListener _listener;
    private static Thread _serverThread;
    private static bool _running;
    private static int _port = 9876;
    private static readonly List<string> _consoleLog = new(200);

    // Session auth
    private static string _readToken;
    private static string _writeToken;
    private const string TokenHeader = "X-Hermes-Bridge-Token";
    private const string TokenFileRelative = "Library/HermesBridge.token";
    private const int MaxBodyBytes = 1024 * 1024;   // 1 MiB
    private const int MaxNameLength = 128;
    private const int MaxMenuPathLength = 200;

    private enum BridgePermission { Read, Write }

    private struct Route
    {
        public string Method;
        public BridgePermission Permission;
        public bool NeedsBody;
    }

    private static readonly Dictionary<string, Route> Routes = new Dictionary<string, Route>
    {
        ["ping"] = new Route { Method = "GET", Permission = BridgePermission.Read },
        ["scene/hierarchy"] = new Route { Method = "GET", Permission = BridgePermission.Read },
        ["scene/active"] = new Route { Method = "GET", Permission = BridgePermission.Read },
        ["gameobject"] = new Route { Method = "GET", Permission = BridgePermission.Read },
        ["gameobject/create"] = new Route { Method = "POST", Permission = BridgePermission.Write, NeedsBody = true },
        ["component/add"] = new Route { Method = "POST", Permission = BridgePermission.Write, NeedsBody = true },
        ["property/set"] = new Route { Method = "PATCH", Permission = BridgePermission.Write, NeedsBody = true },
        ["console"] = new Route { Method = "GET", Permission = BridgePermission.Read },
        ["compile"] = new Route { Method = "POST", Permission = BridgePermission.Write },
        ["menu/click"] = new Route { Method = "POST", Permission = BridgePermission.Write, NeedsBody = true },
        ["assets/list"] = new Route { Method = "GET", Permission = BridgePermission.Read },
        ["asset/create"] = new Route { Method = "POST", Permission = BridgePermission.Write, NeedsBody = true },
        ["project/info"] = new Route { Method = "GET", Permission = BridgePermission.Read },
    };

    private const string MenuPath = "Window/Hermes Bridge/";

    // =========================================================================
    // Menu items
    // =========================================================================

    [MenuItem(MenuPath + "Start Server", false, 1)]
    public static void StartServer() => Start(_port);

    [MenuItem(MenuPath + "Start Server", true)]
    public static bool StartServerValidate() => !_running;

    [MenuItem(MenuPath + "Stop Server", false, 2)]
    public static void StopServer() => Stop();

    [MenuItem(MenuPath + "Stop Server", true)]
    public static bool StopServerValidate() => _running;

    [MenuItem(MenuPath + "Show Status", false, 10)]
    public static void ShowStatus()
    {
        var status = _running
            ? $"✅ Running on http://localhost:{_port}\nToken file: {GetTokenFilePath()}"
            : "⏹ Stopped";
        EditorUtility.DisplayDialog("Hermes Bridge", status, "OK");
    }

    // =========================================================================
    // Session authentication
    // =========================================================================

    private static string GetProjectRoot() =>
        Path.GetFullPath(Path.Combine(Application.dataPath, ".."));

    private static string GetTokenFilePath() =>
        Path.Combine(GetProjectRoot(), TokenFileRelative.Replace('/', Path.DirectorySeparatorChar));

    private static string GenerateToken()
    {
        var bytes = new byte[32];
        using (var rng = RandomNumberGenerator.Create())
            rng.GetBytes(bytes);
        var sb = new StringBuilder(bytes.Length * 2);
        foreach (var b in bytes)
            sb.Append(b.ToString("x2"));
        return sb.ToString();
    }

    /// <summary>Issue fresh read/write session tokens and publish them to Library/HermesBridge.token.</summary>
    private static void IssueSessionTokens()
    {
        _readToken = GenerateToken();
        _writeToken = GenerateToken();
        try
        {
            var tokenPath = GetTokenFilePath();
            Directory.CreateDirectory(Path.GetDirectoryName(tokenPath));
            File.WriteAllText(tokenPath,
                "read=" + _readToken + "\n" + "write=" + _writeToken + "\n",
                new UTF8Encoding(false));
            RestrictTokenFilePermissions(tokenPath);
            Debug.Log($"[HermesBridge] 🔑 Session tokens written to {tokenPath}");
        }
        catch (Exception ex)
        {
            Debug.LogError($"[HermesBridge] Could not write token file: {ex.Message}. " +
                           "Clients must pass the token explicitly.");
        }
    }

    /// <summary>Clear tokens and remove the token file so a stopped bridge leaves no usable credential.</summary>
    private static void RevokeSessionTokens()
    {
        _readToken = null;
        _writeToken = null;
        try { File.Delete(GetTokenFilePath()); } catch { }
    }

    /// <summary>
    /// Restrict the token file to the current user only.
    /// Windows: remove inherited ACEs and grant only the current user full control.
    /// macOS/Linux: chmod 600. Failures are logged, never fatal.
    /// </summary>
    private static void RestrictTokenFilePermissions(string path)
    {
        try
        {
            if (Path.DirectorySeparatorChar == '\\')
            {
                string user = Environment.UserDomainName + "\\" + Environment.UserName;
                RunPermissionTool("icacls", $"\"{path}\" /inheritance:r /grant:r \"{user}:F\"");
            }
            else
            {
                RunPermissionTool("chmod", $"600 \"{path}\"");
            }
        }
        catch (Exception ex)
        {
            Debug.LogWarning($"[HermesBridge] Could not restrict token file permissions: {ex.Message}");
        }
    }

    private static void RunPermissionTool(string fileName, string arguments)
    {
        var psi = new System.Diagnostics.ProcessStartInfo
        {
            FileName = fileName,
            Arguments = arguments,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        using (var proc = System.Diagnostics.Process.Start(psi))
        {
            if (proc == null) throw new InvalidOperationException(fileName + " could not be started");
            if (!proc.WaitForExit(5000))
            {
                try { proc.Kill(); } catch { }
                throw new TimeoutException(fileName + " timed out");
            }
            if (proc.ExitCode != 0)
            {
                string err = proc.StandardError.ReadToEnd().Trim();
                throw new InvalidOperationException($"{fileName} exit {proc.ExitCode}: {err}");
            }
        }
    }

    private static bool TokenEquals(string a, string b)
    {
        if (string.IsNullOrEmpty(a) || string.IsNullOrEmpty(b)) return false;
        var ba = Encoding.UTF8.GetBytes(a);
        var bb = Encoding.UTF8.GetBytes(b);
        if (ba.Length != bb.Length) return false;
        int diff = 0;
        for (int i = 0; i < ba.Length; i++) diff |= ba[i] ^ bb[i];
        return diff == 0;
    }

    /// <summary>0 = allowed, 401 = unauthenticated, 403 = authenticated but lacking rights.</summary>
    private static int CheckAuth(HttpListenerRequest req, BridgePermission required)
    {
        if (string.IsNullOrEmpty(_writeToken) || string.IsNullOrEmpty(_readToken)) return 401;
        var presented = req.Headers[TokenHeader];
        if (string.IsNullOrEmpty(presented)) return 401;
        bool isWrite = TokenEquals(presented, _writeToken);
        bool isRead = TokenEquals(presented, _readToken);
        if (!isWrite && !isRead) return 401;
        if (required == BridgePermission.Write && !isWrite) return 403;
        return 0;
    }

    private static bool IsLocalRequest(HttpListenerRequest req)
    {
        var remote = req.RemoteEndPoint?.Address;
        if (remote == null || !IPAddress.IsLoopback(remote)) return false;
        var host = req.Url?.Host ?? "";
        return host.Equals("localhost", StringComparison.OrdinalIgnoreCase)
            || host == "127.0.0.1"
            || host == "::1";
    }

    private static void WriteResponse(HttpListenerContext context, int statusCode,
                                      BridgeResponse response, long elapsedMs)
    {
        try
        {
            context.Response.StatusCode = statusCode;
            var json = JsonUtility.ToJson(response, true);
            var buffer = Encoding.UTF8.GetBytes(json);
            context.Response.ContentType = "application/json; charset=utf-8";
            context.Response.ContentLength64 = buffer.Length;
            context.Response.Headers.Add("X-Elapsed-Ms", elapsedMs.ToString());
            context.Response.OutputStream.Write(buffer, 0, buffer.Length);
            context.Response.OutputStream.Close();
        }
        catch (Exception ex)
        {
            Debug.LogWarning($"[HermesBridge] Failed to write response: {ex.Message}");
        }
    }

    private static void SendError(HttpListenerContext context, int statusCode, string message, long elapsedMs)
    {
        var response = new BridgeResponse
        {
            success = false,
            error = message,
            timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(),
        };
        WriteResponse(context, statusCode, response, elapsedMs);
    }

    // =========================================================================
    // Server lifecycle
    // =========================================================================

    public static void Start(int port = 9876)
    {
        if (_running) return;
        _port = port;

        IssueSessionTokens();

        try
        {
            _listener = new HttpListener();
            _listener.Prefixes.Add($"http://localhost:{_port}/");
            _listener.Prefixes.Add($"http://127.0.0.1:{_port}/");
            _listener.Start();
        }
        catch (HttpListenerException ex)
        {
            Debug.LogError($"[HermesBridge] Cannot start on port {_port}: {ex.Message}");
            EditorUtility.DisplayDialog("Hermes Bridge Error",
                $"Cannot listen on port {_port}.\n\nRun as admin or change port:\n  HermesBridge.SetPort(9877);", "OK");
            RevokeSessionTokens();
            return;
        }

        _running = true;
        _serverThread = new Thread(ListenLoop) { IsBackground = true, Name = "HermesBridge" };
        _serverThread.Start();

        // Hook into console logging
        Application.logMessageReceived += OnLogMessage;

        Debug.Log($"[HermesBridge] 🟢 Started on http://localhost:{_port}");
        EditorApplication.update += OnEditorUpdate;
    }

    public static void Stop()
    {
        if (!_running) return;
        _running = false;

        try { _listener?.Stop(); } catch { }
        try { _listener?.Close(); } catch { }

        RevokeSessionTokens();

        Application.logMessageReceived -= OnLogMessage;
        EditorApplication.update -= OnEditorUpdate;
        Debug.Log("[HermesBridge] 🔴 Stopped");
    }

    public static void SetPort(int port)
    {
        if (_running)
        {
            Stop();
            _port = port;
            Start(port);
        }
        else
        {
            _port = port;
        }
    }

    private static void OnEditorUpdate()
    {
        // Keep the bridge alive — drain pending requests
        if (!_running) return;
    }

    private static void OnLogMessage(string message, string stackTrace, LogType type)
    {
        lock (_consoleLog)
        {
            var entry = $"[{type}] {message}";
            if (!string.IsNullOrEmpty(stackTrace))
                entry += $"\n  {stackTrace.Split('\n').FirstOrDefault() ?? ""}";
            _consoleLog.Add(entry);
            if (_consoleLog.Count > 200)
                _consoleLog.RemoveRange(0, _consoleLog.Count - 200);
        }
    }

    // =========================================================================
    // HTTP listen loop
    // =========================================================================

    private static void ListenLoop()
    {
        while (_running)
        {
            try
            {
                var context = _listener.GetContext();
                ThreadPool.QueueUserWorkItem(_ => HandleRequest(context));
            }
            catch (HttpListenerException) { break; }
            catch (ThreadAbortException) { break; }
            catch (Exception ex)
            {
                if (_running)
                    Debug.LogError($"[HermesBridge] Listen error: {ex.Message}");
                break;
            }
        }
    }

    private static void HandleRequest(HttpListenerContext context)
    {
        var sw = System.Diagnostics.Stopwatch.StartNew();
        var response = new BridgeResponse { timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() };

        try
        {
            var req = context.Request;
            var path = (req.Url.AbsolutePath ?? "/").Trim('/');
            var method = req.HttpMethod;

            if (!IsLocalRequest(req))
            {
                sw.Stop();
                SendError(context, 403, "Local requests only.", sw.ElapsedMilliseconds);
                return;
            }

            if (!Routes.TryGetValue(path, out var route))
            {
                sw.Stop();
                SendError(context, 404, $"Unknown endpoint: {method} /{path}", sw.ElapsedMilliseconds);
                return;
            }

            int authStatus = CheckAuth(req, route.Permission);
            if (authStatus != 0)
            {
                sw.Stop();
                SendError(context, authStatus,
                    authStatus == 401
                        ? $"Missing or invalid {TokenHeader} header."
                        : "Read token cannot call a write endpoint.",
                    sw.ElapsedMilliseconds);
                return;
            }

            if (!string.Equals(method, route.Method, StringComparison.OrdinalIgnoreCase))
            {
                sw.Stop();
                SendError(context, 405, $"Method {method} not allowed for /{path}; use {route.Method}.",
                    sw.ElapsedMilliseconds);
                return;
            }

            if (req.ContentLength64 > MaxBodyBytes)
            {
                sw.Stop();
                SendError(context, 413, $"Request body exceeds {MaxBodyBytes} bytes.", sw.ElapsedMilliseconds);
                return;
            }

            // Parse JSON body for endpoints that need one
            BridgeRequest body = null;
            if (route.NeedsBody)
            {
                string json = null;
                if (req.HasEntityBody)
                {
                    using var reader = new StreamReader(req.InputStream, req.ContentEncoding ?? Encoding.UTF8);
                    json = reader.ReadToEnd();
                }
                if (string.IsNullOrWhiteSpace(json) || json.Length > MaxBodyBytes)
                {
                    sw.Stop();
                    SendError(context, 400, "A JSON body is required.", sw.ElapsedMilliseconds);
                    return;
                }
                try { body = JsonUtility.FromJson<BridgeRequest>(json); } catch { body = null; }
                if (body == null)
                {
                    sw.Stop();
                    SendError(context, 400, "Invalid JSON body.", sw.ElapsedMilliseconds);
                    return;
                }
            }

            // Parse query params
            var query = System.Web.HttpUtility.ParseQueryString(req.Url.Query);

            // Route
            switch (path)
            {
                case "ping":
                    response.success = true;
                    response.data = new { status = "ok", unityVersion = Application.unityVersion, project = Application.productName };
                    break;

                case "scene/hierarchy":
                    response.success = true;
                    response.data = GetSceneHierarchy();
                    break;

                case "scene/active":
                    response.success = true;
                    var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();
                    response.data = new { name = scene.name, path = scene.path, buildIndex = scene.buildIndex, rootCount = scene.rootCount };
                    break;

                case "gameobject":
                    var go = FindGameObject(query["name"], query["path"]);
                    if (go != null)
                    {
                        response.success = true;
                        response.data = SerializeGameObject(go);
                    }
                    else
                    {
                        response.success = false;
                        response.error = $"GameObject not found: {query["name"] ?? query["path"]}";
                    }
                    break;

                case "gameobject/create":
                    response = CreateGameObject(body, response);
                    break;

                case "component/add":
                    response = AddComponent(body, response);
                    break;

                case "property/set":
                    response = SetProperty(body, response);
                    break;

                case "console":
                    response.success = true;
                    response.data = GetConsole(query["filter"], int.TryParse(query["limit"], out var l) ? l : 50);
                    break;

                case "compile":
                    response.success = true;
                    EditorApplication.ExecuteMenuItem("Assets/Refresh");
                    response.data = new { message = "Compilation triggered (Ctrl+R / Assets > Refresh)" };
                    break;

                case "menu/click":
                    response = ExecuteMenu(body, response);
                    break;

                case "assets/list":
                    response.success = true;
                    response.data = ListAssets(query["folder"] ?? "Assets");
                    break;

                case "asset/create":
                    response = CreateAsset(body, response);
                    break;

                case "project/info":
                    response.success = true;
                    response.data = GetProjectInfo();
                    break;

                default:
                    response.success = false;
                    response.error = $"Unknown endpoint: {method} /{path}";
                    break;
            }
        }
        catch (Exception ex)
        {
            response.success = false;
            response.error = $"{ex.GetType().Name}: {ex.Message}";
        }

        // Send response
        sw.Stop();
        WriteResponse(context, 200, response, sw.ElapsedMilliseconds);
    }

    // =========================================================================
    // Scene operations
    // =========================================================================

    private static List<object> GetSceneHierarchy()
    {
        var roots = UnityEngine.SceneManagement.SceneManager.GetActiveScene().GetRootGameObjects();
        return roots.Select(SerializeTransform).ToList();
    }

    private static object SerializeTransform(GameObject go)
    {
        var t = go.transform;
        return new
        {
            name = go.name,
            tag = go.tag,
            layer = LayerMask.LayerToName(go.layer),
            active = go.activeSelf,
            activeInHierarchy = go.activeInHierarchy,
            position = new[] { t.position.x, t.position.y, t.position.z },
            rotation = new[] { t.rotation.eulerAngles.x, t.rotation.eulerAngles.y, t.rotation.eulerAngles.z },
            scale = new[] { t.localScale.x, t.localScale.y, t.localScale.z },
            components = go.GetComponents<Component>().Select(c => c?.GetType().Name).Where(n => n != null),
            children = t.Cast<Transform>().Select(child => SerializeTransform(child.gameObject)).ToList(),
        };
    }

    private static object SerializeGameObject(GameObject go)
    {
        var result = new Dictionary<string, object>
        {
            ["name"] = go.name,
            ["tag"] = go.tag,
            ["layer"] = LayerMask.LayerToName(go.layer),
            ["active"] = go.activeSelf,
            ["position"] = new[] { go.transform.position.x, go.transform.position.y, go.transform.position.z },
            ["rotation"] = new[] { go.transform.rotation.eulerAngles.x, go.transform.rotation.eulerAngles.y, go.transform.rotation.eulerAngles.z },
            ["scale"] = new[] { go.transform.localScale.x, go.transform.localScale.y, go.transform.localScale.z },
            ["components"] = new List<object>(),
        };

        foreach (var comp in go.GetComponents<Component>())
        {
            if (comp == null) continue;
            var compInfo = new Dictionary<string, object>
            {
                ["type"] = comp.GetType().FullName,
                ["properties"] = new Dictionary<string, object>(),
            };

            // Read serializable/public properties
            var props = (Dictionary<string, object>)compInfo["properties"];
            foreach (var field in comp.GetType().GetFields(BindingFlags.Public | BindingFlags.Instance))
            {
                try { props[field.Name] = field.GetValue(comp); } catch { }
            }
            foreach (var prop in comp.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance)
                         .Where(p => p.CanRead && p.GetIndexParameters().Length == 0))
            {
                try { props[prop.Name] = prop.GetValue(comp); } catch { }
            }

            ((List<object>)result["components"]).Add(compInfo);
        }

        return result;
    }

    // =========================================================================
    // GameObject operations
    // =========================================================================

    private static GameObject FindGameObject(string name, string hierarchyPath)
    {
        if (!string.IsNullOrEmpty(hierarchyPath))
        {
            var parts = hierarchyPath.Split('/');
            GameObject current = null;
            foreach (var part in parts)
            {
                if (string.IsNullOrEmpty(part)) continue;
                if (current == null)
                {
                    current = GameObject.Find(part);
                }
                else
                {
                    var child = current.transform.Find(part);
                    current = child?.gameObject;
                }
                if (current == null) return null;
            }
            return current;
        }

        if (!string.IsNullOrEmpty(name))
            return GameObject.Find(name);

        return null;
    }

    private static BridgeResponse CreateGameObject(BridgeRequest body, BridgeResponse resp)
    {
        var goName = string.IsNullOrEmpty(body.name) ? "New GameObject" : body.name;
        if (goName.Length > MaxNameLength || goName.IndexOfAny(new[] { '\r', '\n' }) >= 0)
        {
            resp.success = false;
            resp.error = $"name exceeds {MaxNameLength} characters or contains a line break";
            return resp;
        }
        var go = new GameObject(goName);

        if (!string.IsNullOrEmpty(body.path))
        {
            var parent = GameObject.Find(body.path);
            if (parent != null)
                go.transform.SetParent(parent.transform, false);
        }

        if (!string.IsNullOrEmpty(body.type))
        {
            try
            {
                var t = Type.GetType(body.type) ?? AppDomain.CurrentDomain.GetAssemblies()
                    .SelectMany(a => a.GetTypes())
                    .FirstOrDefault(t => t.Name == body.type || t.FullName == body.type);
                if (t != null)
                    go.AddComponent(t);
            }
            catch (Exception ex)
            {
                resp.data = new { warning = $"Could not add component {body.type}: {ex.Message}" };
            }
        }

        Undo.RegisterCreatedObjectUndo(go, "Create GameObject");
        Selection.activeGameObject = go;
        resp.success = true;
        resp.data = SerializeGameObject(go);
        return resp;
    }

    private static BridgeResponse AddComponent(BridgeRequest body, BridgeResponse resp)
    {
        var go = FindGameObject(body.name, body.path);
        if (go == null)
        {
            resp.success = false;
            resp.error = $"GameObject not found: {body.name ?? body.path}";
            return resp;
        }

        var type = AppDomain.CurrentDomain.GetAssemblies()
            .SelectMany(a => a.GetTypes())
            .FirstOrDefault(t => t.Name == body.type || t.FullName == body.type);

        if (type == null)
        {
            resp.success = false;
            resp.error = $"Component type not found: {body.type}";
            return resp;
        }

        Undo.AddComponent(go, type);
        resp.success = true;
        resp.data = SerializeGameObject(go);
        return resp;
    }

    private static BridgeResponse SetProperty(BridgeRequest body, BridgeResponse resp)
    {
        var go = FindGameObject(body.name, body.path);
        if (go == null)
        {
            resp.success = false;
            resp.error = $"GameObject not found: {body.name ?? body.path}";
            return resp;
        }

        System.Type compType = null;
        Component targetComp = null;

        if (!string.IsNullOrEmpty(body.component))
        {
            compType = AppDomain.CurrentDomain.GetAssemblies()
                .SelectMany(a => a.GetTypes())
                .FirstOrDefault(t => t.Name == body.component || t.FullName == body.component);
            targetComp = go.GetComponent(compType);
        }
        else
        {
            targetComp = go.transform;
            compType = typeof(Transform);
        }

        if (targetComp == null)
        {
            resp.success = false;
            resp.error = $"Component not found: {body.component}";
            return resp;
        }

        var changed = new List<string>();
        if (body.properties != null)
        {
            if (body.properties.Count > 200)
            {
                resp.success = false;
                resp.error = "Too many properties (max 200 per request)";
                return resp;
            }
            foreach (var kv in body.properties)
            {
                try
                {
                    var field = compType.GetField(kv.Key, BindingFlags.Public | BindingFlags.Instance);
                    if (field != null)
                    {
                        var converted = ConvertValue(kv.Value, field.FieldType);
                        Undo.RecordObject(targetComp, $"Set {kv.Key}");
                        field.SetValue(targetComp, converted);
                        changed.Add(kv.Key);
                        continue;
                    }

                    var prop = compType.GetProperty(kv.Key, BindingFlags.Public | BindingFlags.Instance);
                    if (prop != null && prop.CanWrite)
                    {
                        var converted = ConvertValue(kv.Value, prop.PropertyType);
                        Undo.RecordObject(targetComp, $"Set {kv.Key}");
                        prop.SetValue(targetComp, converted);
                        changed.Add(kv.Key);
                    }
                }
                catch (Exception ex)
                {
                    changed.Add($"{kv.Key}: ERROR ({ex.Message})");
                }
            }
        }

        EditorUtility.SetDirty(targetComp);
        resp.success = true;
        resp.data = new { changed, gameObject = go.name, component = compType?.Name };
        return resp;
    }

    // =========================================================================
    // Console
    // =========================================================================

    private static object GetConsole(string filter, int limit)
    {
        lock (_consoleLog)
        {
            var entries = _consoleLog.AsEnumerable();
            if (!string.IsNullOrEmpty(filter))
                entries = entries.Where(e => e.Contains(filter, StringComparison.OrdinalIgnoreCase));
            return entries.TakeLast(limit).ToList();
        }
    }

    // =========================================================================
    // Menu execution (simulates clicks!)
    // =========================================================================

    private static BridgeResponse ExecuteMenu(BridgeRequest body, BridgeResponse resp)
    {
        if (string.IsNullOrEmpty(body.menuPath))
        {
            resp.success = false;
            resp.error = "menuPath is required";
            return resp;
        }
        if (body.menuPath.Length > MaxMenuPathLength || body.menuPath.IndexOfAny(new[] { '\r', '\n' }) >= 0)
        {
            resp.success = false;
            resp.error = $"menuPath exceeds {MaxMenuPathLength} characters or contains a line break";
            return resp;
        }

        var executed = EditorApplication.ExecuteMenuItem(body.menuPath);
        resp.success = executed;
        resp.data = new { menuPath = body.menuPath, executed };
        if (!executed)
            resp.error = $"Menu item not found or not executable: {body.menuPath}";
        return resp;
    }

    // =========================================================================
    // Assets
    // =========================================================================

    private static object ListAssets(string folder)
    {
        if (!TryResolveAssetFolder(folder, out var fullFolder, out var displayFolder, out var error))
            return new { error, files = Array.Empty<string>() };

        if (!Directory.Exists(fullFolder))
            return new { error = $"Folder not found: {displayFolder}", files = Array.Empty<string>() };

        var assetsRoot = Path.GetFullPath(Application.dataPath);
        var files = Directory.GetFiles(fullFolder, "*.*", SearchOption.AllDirectories)
            // never list anything that resolves outside Assets/
            .Where(f => !f.EndsWith(".meta") && f.StartsWith(assetsRoot, StringComparison.OrdinalIgnoreCase))
            .Select(f => new
            {
                path = f.Replace("\\", "/"),
                name = Path.GetFileName(f),
                ext = Path.GetExtension(f),
                size = new FileInfo(f).Length,
            })
            .Take(200)
            .ToList();

        return new { folder = displayFolder, count = files.Count, files };
    }

    private static BridgeResponse CreateAsset(BridgeRequest body, BridgeResponse resp)
    {
        var type = (body.type ?? "").ToLowerInvariant();
        if (type != "script" && type != "material" && type != "prefab" && type != "folder")
        {
            resp.success = false;
            resp.error = $"Unknown asset type: {body.type}. Use: script, material, prefab, folder";
            return resp;
        }

        if (!IsSafeAssetName(body.name, out var nameError))
        {
            resp.success = false;
            resp.error = nameError;
            return resp;
        }

        if (!TryResolveAssetFolder(body.folder, out var fullFolder, out var displayFolder, out var folderError))
        {
            resp.success = false;
            resp.error = folderError;
            return resp;
        }

        Directory.CreateDirectory(fullFolder);

        switch (type)
        {
            case "script":
                if (!IsValidTypeName(body.name))
                {
                    resp.success = false;
                    resp.error = "script name must be a valid C# class name";
                    return resp;
                }
                var scriptRelPath = $"{displayFolder}/{body.name}.cs";
                var scriptFullPath = Path.Combine(fullFolder, body.name + ".cs");
                if (File.Exists(scriptFullPath))
                {
                    resp.success = false;
                    resp.error = $"Asset already exists: {scriptRelPath}";
                    return resp;
                }
                var scriptContent = body.template ?? GetDefaultScriptTemplate(body.name);
                File.WriteAllText(scriptFullPath, scriptContent, new UTF8Encoding(false));
                AssetDatabase.Refresh();
                resp.success = true;
                resp.data = new { path = scriptRelPath, type = "script" };
                break;

            case "material":
                var matRelPath = $"{displayFolder}/{body.name}.mat";
                if (AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(matRelPath) != null)
                {
                    resp.success = false;
                    resp.error = $"Asset already exists: {matRelPath}";
                    return resp;
                }
                var shader = Shader.Find(body.template ?? "Standard");
                if (shader == null)
                {
                    resp.success = false;
                    resp.error = $"Shader not found: {body.template ?? "Standard"}";
                    return resp;
                }
                var mat = new Material(shader);
                AssetDatabase.CreateAsset(mat, matRelPath);
                resp.success = true;
                resp.data = new { path = matRelPath, type = "material" };
                break;

            case "prefab":
                var prefabRelPath = $"{displayFolder}/{body.name}.prefab";
                if (AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(prefabRelPath) != null)
                {
                    resp.success = false;
                    resp.error = $"Asset already exists: {prefabRelPath}";
                    return resp;
                }
                var prefabGo = new GameObject(body.name);
                PrefabUtility.SaveAsPrefabAsset(prefabGo, prefabRelPath);
                UnityEngine.Object.DestroyImmediate(prefabGo);
                resp.success = true;
                resp.data = new { path = prefabRelPath, type = "prefab" };
                break;

            case "folder":
                var dirRelPath = $"{displayFolder}/{body.name}";
                var dirFullPath = Path.Combine(fullFolder, body.name);
                Directory.CreateDirectory(dirFullPath);
                AssetDatabase.Refresh();
                resp.success = true;
                resp.data = new { path = dirRelPath, type = "folder" };
                break;
        }

        return resp;
    }

    private static string GetDefaultScriptTemplate(string className)
    {
        return $@"using UnityEngine;

public class {className} : MonoBehaviour
{{
    void Start()
    {{
    }}

    void Update()
    {{
    }}
}}
";
    }

    // =========================================================================
    // Project info
    // =========================================================================

    private static object GetProjectInfo()
    {
        return new
        {
            productName = Application.productName,
            companyName = Application.companyName,
            unityVersion = Application.unityVersion,
            platform = Application.platform.ToString(),
            dataPath = Application.dataPath,
            persistentDataPath = Application.persistentDataPath,
            scriptingBackend = PlayerSettings.GetScriptingBackend(BuildTargetGroup.Standalone),
            buildTarget = EditorUserBuildSettings.activeBuildTarget.ToString(),
            scenesInBuild = EditorBuildSettings.scenes
                .Where(s => s.enabled)
                .Select(s => s.path)
                .ToList(),
        };
    }

    // =========================================================================
    // Helpers
    // =========================================================================

    // =========================================================================
    // Request validation helpers
    // =========================================================================

    private static readonly char[] InvalidNameChars =
        Path.GetInvalidFileNameChars().Concat(new[] { '/', '\\', ':', '*', '?', '"', '<', '>', '|' }).Distinct().ToArray();

    private static readonly string[] CSharpKeywords =
    {
        "abstract", "as", "base", "bool", "break", "byte", "case", "catch", "char", "checked", "class",
        "const", "continue", "decimal", "default", "delegate", "do", "double", "else", "enum", "event",
        "explicit", "extern", "false", "finally", "fixed", "float", "for", "foreach", "goto", "if",
        "implicit", "in", "int", "interface", "internal", "is", "lock", "long", "namespace", "new",
        "null", "object", "operator", "out", "override", "params", "private", "protected", "public",
        "readonly", "ref", "return", "sbyte", "sealed", "short", "sizeof", "stackalloc", "static",
        "string", "struct", "switch", "this", "throw", "true", "try", "typeof", "uint", "ulong",
        "unchecked", "unsafe", "ushort", "using", "virtual", "void", "volatile", "while",
    };

    /// <summary>Validate a single asset / folder name (no path separators, no traversal).</summary>
    private static bool IsSafeAssetName(string name, out string error)
    {
        error = null;
        if (string.IsNullOrWhiteSpace(name)) { error = "name is required"; return false; }
        if (name.Length > MaxNameLength) { error = $"name exceeds {MaxNameLength} characters"; return false; }
        if (name.Contains("..")) { error = "name must not contain '..'"; return false; }
        if (name.IndexOfAny(InvalidNameChars) >= 0) { error = "name contains invalid path characters"; return false; }
        if (name.Trim() != name || name.EndsWith(".")) { error = "name has invalid leading/trailing characters"; return false; }
        return true;
    }

    /// <summary>Script names become C# class names, so they must be identifiers and not keywords.</summary>
    private static bool IsValidTypeName(string name)
    {
        if (string.IsNullOrEmpty(name) || name.Length > MaxNameLength) return false;
        if (!(char.IsLetter(name[0]) || name[0] == '_')) return false;
        for (int i = 1; i < name.Length; i++)
        {
            if (!(char.IsLetterOrDigit(name[i]) || name[i] == '_')) return false;
        }
        return !CSharpKeywords.Contains(name);
    }

    /// <summary>
    /// Resolve a request folder to a full path and make sure it stays inside Assets/.
    /// Accepts "Assets", "Assets/Sub" or a bare "Sub" (prefixed with Assets/).
    /// </summary>
    private static bool TryResolveAssetFolder(string folder, out string fullFolder,
                                              out string displayFolder, out string error)
    {
        fullFolder = null;
        displayFolder = null;
        error = null;

        var root = GetProjectRoot();
        var assetsRoot = Path.GetFullPath(Application.dataPath).TrimEnd(Path.DirectorySeparatorChar);
        var rel = (folder ?? "Assets").Replace('\\', '/').Trim();
        if (rel.Length == 0) rel = "Assets";

        if (rel.StartsWith("/") || rel.Contains(":") || rel.Contains(".."))
        {
            error = "folder must be a relative path inside Assets/";
            return false;
        }
        if (!rel.Equals("Assets", StringComparison.OrdinalIgnoreCase)
            && !rel.StartsWith("Assets/", StringComparison.OrdinalIgnoreCase))
        {
            rel = "Assets/" + rel.TrimStart('/');
        }

        var sub = rel.Length > "Assets".Length ? rel.Substring("Assets".Length).TrimStart('/') : "";
        var candidate = Path.GetFullPath(Path.Combine(root, rel.Replace('/', Path.DirectorySeparatorChar)))
            .TrimEnd(Path.DirectorySeparatorChar);
        var comparison = Path.DirectorySeparatorChar == '\\'
            ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
        var prefix = assetsRoot + Path.DirectorySeparatorChar;
        if (!candidate.Equals(assetsRoot, comparison) && !candidate.StartsWith(prefix, comparison))
        {
            error = "folder must stay inside Assets/";
            return false;
        }

        fullFolder = candidate;
        displayFolder = "Assets" + (sub.Length > 0 ? "/" + sub : "");
        return true;
    }

    private static object ConvertValue(string strValue, Type targetType)
    {
        if (targetType == typeof(string)) return strValue;
        if (targetType == typeof(int)) return int.Parse(strValue);
        if (targetType == typeof(float)) return float.Parse(strValue, System.Globalization.CultureInfo.InvariantCulture);
        if (targetType == typeof(double)) return double.Parse(strValue, System.Globalization.CultureInfo.InvariantCulture);
        if (targetType == typeof(bool)) return bool.Parse(strValue);
        if (targetType == typeof(Vector3))
        {
            var parts = strValue.Trim('(', ')').Split(',');
            return new Vector3(float.Parse(parts[0]), float.Parse(parts[1]), float.Parse(parts[2]));
        }
        if (targetType == typeof(Color))
        {
            var parts = strValue.Trim('(', ')').Split(',');
            return new Color(float.Parse(parts[0]), float.Parse(parts[1]), float.Parse(parts[2]), parts.Length > 3 ? float.Parse(parts[3]) : 1f);
        }
        if (targetType.IsEnum) return Enum.Parse(targetType, strValue);
        return strValue; // fallback
    }
}
#endif
