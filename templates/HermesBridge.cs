// HermesBridge.cs — Place in Assets/Editor/
// HTTP bridge allowing Hermes/ToolCase to control the Unity Editor live.
//
// Start: HermesBridge > Start Server (Window menu)
// Port: 9876 (configurable)
//
// Endpoints:
//   GET  /ping              → health check
//   GET  /scene/hierarchy   → full scene tree with components
//   GET  /scene/active      → active scene name + path
//   GET  /gameobject?name=X → find game object by name
//   GET  /gameobject?path=X → find by hierarchy path
//   POST /gameobject/create → create new game object
//   POST /component/add     → add component to game object
//   PATCH /property/set     → set component property value
//   GET  /console           → read recent console messages
//   POST /compile           → trigger script recompilation
//   POST /menu/click        → execute a menu item by path
//   GET  /assets/list       → list assets in a folder
//   POST /asset/create      → create script/material/prefab
//   GET  /project/info      → project metadata

#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Reflection;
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
        var status = _running ? $"✅ Running on http://localhost:{_port}" : "⏹ Stopped";
        EditorUtility.DisplayDialog("Hermes Bridge", status, "OK");
    }

    // =========================================================================
    // Server lifecycle
    // =========================================================================

    public static void Start(int port = 9876)
    {
        if (_running) return;
        _port = port;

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
            var path = req.Url.AbsolutePath.Trim('/');
            var method = req.HttpMethod;

            // Parse JSON body for POST/PATCH
            BridgeRequest body = null;
            if ((method == "POST" || method == "PATCH") && req.HasEntityBody)
            {
                using var reader = new StreamReader(req.InputStream, req.ContentEncoding);
                var json = reader.ReadToEnd();
                try { body = JsonUtility.FromJson<BridgeRequest>(json); } catch { }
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

                case "gameobject/create" when body != null:
                    response = CreateGameObject(body, response);
                    break;

                case "component/add" when body != null:
                    response = AddComponent(body, response);
                    break;

                case "property/set" when body != null:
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

                case "menu/click" when body != null:
                    response = ExecuteMenu(body, response);
                    break;

                case "assets/list":
                    response.success = true;
                    response.data = ListAssets(query["folder"] ?? "Assets");
                    break;

                case "asset/create" when body != null:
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
        var json = JsonUtility.ToJson(response, true);
        var buffer = Encoding.UTF8.GetBytes(json);
        context.Response.ContentType = "application/json; charset=utf-8";
        context.Response.ContentLength64 = buffer.Length;
        context.Response.Headers.Add("X-Elapsed-Ms", sw.ElapsedMilliseconds.ToString());
        context.Response.OutputStream.Write(buffer, 0, buffer.Length);
        context.Response.OutputStream.Close();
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
        var go = new GameObject(body.name ?? "New GameObject");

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
        if (!folder.StartsWith("Assets"))
            folder = "Assets/" + folder.TrimStart('/');

        if (!Directory.Exists(folder))
            return new { error = $"Folder not found: {folder}", files = Array.Empty<string>() };

        var files = Directory.GetFiles(folder, "*.*", SearchOption.AllDirectories)
            .Where(f => !f.EndsWith(".meta"))
            .Select(f => new
            {
                path = f.Replace("\\", "/"),
                name = Path.GetFileName(f),
                ext = Path.GetExtension(f),
                size = new FileInfo(f).Length,
            })
            .Take(200)
            .ToList();

        return new { folder, count = files.Count, files };
    }

    private static BridgeResponse CreateAsset(BridgeRequest body, BridgeResponse resp)
    {
        var folder = body.folder ?? "Assets";
        if (!folder.StartsWith("Assets")) folder = "Assets/" + folder.TrimStart('/');

        if (!Directory.Exists(folder))
            Directory.CreateDirectory(folder);

        switch (body.type?.ToLower())
        {
            case "script":
                var scriptPath = $"{folder}/{body.name ?? "NewScript"}.cs";
                var scriptContent = body.template ?? GetDefaultScriptTemplate(body.name ?? "NewScript");
                File.WriteAllText(scriptPath, scriptContent, Encoding.UTF8);
                AssetDatabase.Refresh();
                resp.success = true;
                resp.data = new { path = scriptPath, type = "script" };
                break;

            case "material":
                var mat = new Material(Shader.Find(body.template ?? "Standard"));
                var matPath = $"{folder}/{body.name ?? "NewMaterial"}.mat";
                AssetDatabase.CreateAsset(mat, matPath);
                resp.success = true;
                resp.data = new { path = matPath, type = "material" };
                break;

            case "prefab":
                var prefabGo = new GameObject(body.name ?? "NewPrefab");
                var prefabPath = $"{folder}/{body.name ?? "NewPrefab"}.prefab";
                PrefabUtility.SaveAsPrefabAsset(prefabGo, prefabPath);
                UnityEngine.Object.DestroyImmediate(prefabGo);
                resp.success = true;
                resp.data = new { path = prefabPath, type = "prefab" };
                break;

            case "folder":
                var dirPath = $"{folder}/{body.name ?? "NewFolder"}";
                Directory.CreateDirectory(dirPath);
                AssetDatabase.Refresh();
                resp.success = true;
                resp.data = new { path = dirPath, type = "folder" };
                break;

            default:
                resp.success = false;
                resp.error = $"Unknown asset type: {body.type}. Use: script, material, prefab, folder";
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
