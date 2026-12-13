package in.kisanmitra.app;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.ClipData;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.text.InputType;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.GeolocationPermissions;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebMessage;
import android.webkit.WebMessagePort;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.Set;

public final class MainActivity extends Activity {
    private static final Uri HOSTED_ORIGIN = Uri.parse("https://kisan-mitra-928c.onrender.com");
    private static final int PICK_FILE = 31;
    private static final int WEB_PERMISSIONS = 32;
    private static final int NATIVE_CAPTURE = 34;
    private static final int WEB_LOCATION = 35;
    private static final int SPEECH_PERMISSION = 36;
    private WebView web;
    private Uri origin;
    private WebMessagePort channel;
    private boolean channelReady;
    private SpeechRecognizer recognizer;
    private String pendingSpeechLocale;
    private ValueCallback<Uri[]> picker;
    private WebChromeClient.FileChooserParams pendingChooser;
    private PermissionRequest pendingPermission;
    private File captureFile;
    private Uri captureUri;
    private GeolocationPermissions.Callback pendingLocation;
    private String locationOrigin;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        File[] oldCaptures = getCacheDir().listFiles((directory, name) -> name.startsWith("capture-"));
        if (oldCaptures != null) for (File file : oldCaptures) if (file.lastModified() < System.currentTimeMillis() - 3_600_000) file.delete();
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setFitsSystemWindows(true);

        Button setup = new Button(this);
        setup.setText("Server / సర్వర్ / सर्वर");
        setup.setTextColor(Color.rgb(22, 90, 55));
        setup.setOnClickListener(view -> chooseServer());
        root.addView(setup, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setMediaPlaybackRequiresUserGesture(false);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMixedContentMode(android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        web.setWebViewClient(new Browser());
        web.setWebChromeClient(new Chrome());
        root.addView(web, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        setContentView(root);

        origin = parseOrigin(getPreferences(MODE_PRIVATE).getString("origin", ""));
        if (origin == null) origin = HOSTED_ORIGIN;
        web.loadUrl(origin.toString());
    }

    private static Uri parseOrigin(String input) {
        String value = input.trim();
        if (value.isEmpty() || value.matches(".*[\\s\\\\].*")) return null;
        if (!value.contains("://")) value = "https://" + value;
        Uri uri = Uri.parse(value);
        if (!"https".equals(uri.getScheme()) || uri.getHost() == null || uri.getHost().isEmpty()
                || uri.getUserInfo() != null || uri.getQuery() != null || uri.getFragment() != null
                || !(uri.getPath() == null || uri.getPath().isEmpty() || "/".equals(uri.getPath()))) return null;
        return Uri.parse("https://" + uri.getEncodedAuthority());
    }

    private boolean sameOrigin(Uri uri) {
        return origin != null && "https".equals(uri.getScheme()) && origin.getHost().equalsIgnoreCase(uri.getHost())
                && effectivePort(origin) == effectivePort(uri) && uri.getUserInfo() == null;
    }

    private static int effectivePort(Uri uri) {
        return uri.getPort() < 0 ? 443 : uri.getPort();
    }

    private void chooseServer() {
        EditText field = new EditText(this);
        field.setSingleLine();
        field.setHint("https://your-kisan-mitra-server");
        field.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        if (origin != null) field.setText(origin.toString());
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Connect to Kisan Mitra")
                .setMessage("Enter the HTTPS address of your Kisan Mitra server.")
                .setView(field).setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton("Connect", null).create();
        dialog.setOnShowListener(view -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(button -> {
            Uri candidate = parseOrigin(field.getText().toString());
            if (candidate == null) {
                field.setError("Enter a valid HTTPS server address.");
                return;
            }
            closeChannel();
            origin = candidate;
            getPreferences(MODE_PRIVATE).edit().putString("origin", candidate.toString()).apply();
            web.loadUrl(candidate.toString());
            dialog.dismiss();
        }));
        dialog.show();
    }

    private final class Browser extends WebViewClient {
        @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri destination = request.getUrl();
            if (sameOrigin(destination)) return false;
            if (request.isForMainFrame() && "https".equals(destination.getScheme())) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, destination));
                } catch (ActivityNotFoundException ignored) {
                    Toast.makeText(MainActivity.this, "No browser available", Toast.LENGTH_SHORT).show();
                }
            }
            return true;
        }

        @Override public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
            closeChannel();
        }

        @Override public void onPageFinished(WebView view, String url) {
            if (!sameOrigin(Uri.parse(url))) return;
            offerSpeech();
            view.postDelayed(() -> {
                if (!isFinishing() && !channelReady && url.equals(web.getUrl())) offerSpeech();
            }, 1200);
        }
    }

    private final class Chrome extends WebChromeClient {
        @Override public void onPermissionRequest(PermissionRequest request) {
            if (!sameOrigin(request.getOrigin()) || pendingPermission != null) {
                request.deny();
                return;
            }
            Set<String> needed = new LinkedHashSet<>();
            for (String resource : request.getResources()) {
                String permission = permissionFor(resource);
                if (permission != null && checkSelfPermission(permission) != PackageManager.PERMISSION_GRANTED) {
                    needed.add(permission);
                }
            }
            if (needed.isEmpty()) grantApproved(request);
            else {
                pendingPermission = request;
                requestPermissions(needed.toArray(new String[0]), WEB_PERMISSIONS);
            }
        }

        @Override public void onPermissionRequestCanceled(PermissionRequest request) {
            if (request == pendingPermission) pendingPermission = null;
        }

        @Override public void onGeolocationPermissionsShowPrompt(String site, GeolocationPermissions.Callback callback) {
            if (!sameOrigin(Uri.parse(site)) || pendingLocation != null) {
                callback.invoke(site, false, false);
            } else if (checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
                callback.invoke(site, true, false);
            } else {
                pendingLocation = callback;
                locationOrigin = site;
                requestPermissions(new String[]{Manifest.permission.ACCESS_COARSE_LOCATION}, WEB_LOCATION);
            }
        }

        @Override public void onGeolocationPermissionsHidePrompt() {
            pendingLocation = null;
            locationOrigin = null;
        }

        @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
            if (picker != null) picker.onReceiveValue(null);
            picker = callback;
            if (captureType(params) != null
                    && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                pendingChooser = params;
                requestPermissions(new String[]{Manifest.permission.CAMERA}, NATIVE_CAPTURE);
            } else openPicker(params);
            return true;
        }
    }

    private static String captureType(WebChromeClient.FileChooserParams params) {
        String[] types = params.getAcceptTypes();
        if (params.isCaptureEnabled() && types.length == 1) {
            if (types[0].startsWith("image/")) return "image";
            if (types[0].startsWith("video/")) return "video";
        }
        return null;
    }

    private void openPicker(WebChromeClient.FileChooserParams params) {
        if (picker == null) return;
        try {
            String type = captureType(params);
            if ("image".equals(type) && launchPhoto() || "video".equals(type) && launchVideo()) return;
            startActivityForResult(params.createIntent(), PICK_FILE);
        } catch (ActivityNotFoundException | SecurityException error) {
            picker.onReceiveValue(null);
            picker = null;
        }
    }

    private boolean launchPhoto() {
        Intent camera = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
        if (camera.resolveActivity(getPackageManager()) == null
                || checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) return false;
        try {
            captureFile = File.createTempFile("capture-", ".jpg", getCacheDir());
            captureUri = Uri.parse("content://in.kisanmitra.app.capture/" + captureFile.getName());
            camera.putExtra(MediaStore.EXTRA_OUTPUT, captureUri);
            camera.setClipData(ClipData.newRawUri("Kisan Mitra crop photo", captureUri));
            camera.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivityForResult(camera, PICK_FILE);
            return true;
        } catch (IOException | ActivityNotFoundException | SecurityException error) {
            if (captureFile != null) captureFile.delete();
            captureFile = null;
            captureUri = null;
            return false;
        }
    }

    private boolean launchVideo() {
        Intent camera = new Intent(MediaStore.ACTION_VIDEO_CAPTURE).putExtra(MediaStore.EXTRA_DURATION_LIMIT, 30);
        if (camera.resolveActivity(getPackageManager()) == null
                || checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) return false;
        try {
            startActivityForResult(camera, PICK_FILE);
            return true;
        } catch (ActivityNotFoundException | SecurityException error) {
            return false;
        }
    }

    private static String permissionFor(String resource) {
        if (PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(resource)) return Manifest.permission.CAMERA;
        if (PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(resource)) return Manifest.permission.RECORD_AUDIO;
        return null;
    }

    private void grantApproved(PermissionRequest request) {
        ArrayList<String> allowed = new ArrayList<>();
        for (String resource : request.getResources()) {
            String permission = permissionFor(resource);
            if (permission != null && checkSelfPermission(permission) == PackageManager.PERMISSION_GRANTED) {
                allowed.add(resource);
            }
        }
        if (allowed.isEmpty() || !sameOrigin(request.getOrigin())) request.deny();
        else request.grant(allowed.toArray(new String[0]));
    }

    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] grants) {
        super.onRequestPermissionsResult(code, permissions, grants);
        if (code == WEB_LOCATION && pendingLocation != null) {
            boolean allowed = sameOrigin(Uri.parse(locationOrigin))
                    && checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
            pendingLocation.invoke(locationOrigin, allowed, false);
            pendingLocation = null;
            locationOrigin = null;
        }
        if (code == NATIVE_CAPTURE && pendingChooser != null) {
            WebChromeClient.FileChooserParams params = pendingChooser;
            pendingChooser = null;
            openPicker(params);
        }
        if (code == WEB_PERMISSIONS && pendingPermission != null) {
            PermissionRequest request = pendingPermission;
            pendingPermission = null;
            if (web.getUrl() != null && sameOrigin(Uri.parse(web.getUrl()))) grantApproved(request);
            else request.deny();
        }
        if (code == SPEECH_PERMISSION && pendingSpeechLocale != null) {
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                startPendingSpeech();
            } else {
                pendingSpeechLocale = null;
                sendSpeech(null, "permission");
            }
        }
    }

    private void offerSpeech() {
        if (!SpeechRecognizer.isRecognitionAvailable(this)) return;
        closeChannel();
        WebMessagePort[] messaging = web.createWebMessageChannel();
        channel = messaging[0];
        channel.setWebMessageCallback(new WebMessagePort.WebMessageCallback() {
            @Override public void onMessage(WebMessagePort source, WebMessage message) {
                if (source != channel || web.getUrl() == null || !sameOrigin(Uri.parse(web.getUrl()))) return;
                receiveSpeech(message.getData());
            }
        });
        web.postWebMessage(new WebMessage("kisan-native-v1", new WebMessagePort[]{messaging[1]}), origin);
    }

    private void receiveSpeech(String raw) {
        if ("ready".equals(raw)) {
            channelReady = true;
            return;
        }
        if (!channelReady) return;
        if ("capabilities".equals(raw)) {
            postSpeech("{\"inline\":true}");
        } else if ("cancel".equals(raw)) {
            pendingSpeechLocale = null;
            releaseRecognizer();
        } else if (recognizer == null && pendingSpeechLocale == null
                && ("te-IN".equals(raw) || "hi-IN".equals(raw) || "en-IN".equals(raw))) {
            pendingSpeechLocale = raw;
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                startPendingSpeech();
            } else {
                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, SPEECH_PERMISSION);
            }
        }
    }

    private void startPendingSpeech() {
        if (pendingSpeechLocale == null || !hasWindowFocus()
                || checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) return;
        String locale = pendingSpeechLocale;
        pendingSpeechLocale = null;
        startSpeech(locale);
    }

    private void startSpeech(String locale) {
        if (!channelReady || isFinishing() || web.getUrl() == null || !sameOrigin(Uri.parse(web.getUrl()))) return;
        Intent prompt = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, locale)
                .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 4);
        try {
            SpeechRecognizer current = SpeechRecognizer.createSpeechRecognizer(this);
            recognizer = current;
            current.setRecognitionListener(new RecognitionListener() {
                @Override public void onReadyForSpeech(Bundle params) {
                    if (recognizer == current) postSpeech("{\"listening\":true}");
                }
                @Override public void onBeginningOfSpeech() { }
                @Override public void onRmsChanged(float rms) { }
                @Override public void onBufferReceived(byte[] buffer) { }
                @Override public void onEndOfSpeech() { }
                @Override public void onPartialResults(Bundle results) { }
                @Override public void onEvent(int event, Bundle params) { }

                @Override public void onResults(Bundle results) {
                    if (recognizer != current) return;
                    ArrayList<String> words = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    releaseRecognizer();
                    sendSpeech(words, words == null || words.isEmpty() ? "noSpeech" : null);
                }

                @Override public void onError(int error) {
                    if (recognizer != current) return;
                    releaseRecognizer();
                    String reason;
                    switch (error) {
                        case SpeechRecognizer.ERROR_NO_MATCH:
                        case SpeechRecognizer.ERROR_SPEECH_TIMEOUT:
                            reason = "noSpeech";
                            break;
                        case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS:
                            reason = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
                                    ? "voiceUnavailable" : "permission";
                            break;
                        default:
                            reason = "voiceUnavailable";
                    }
                    sendSpeech(null, reason);
                }
            });
            current.startListening(prompt);
        } catch (IllegalStateException | SecurityException error) {
            releaseRecognizer();
            sendSpeech(null, "voiceUnavailable");
        }
    }

    private void releaseRecognizer() {
        SpeechRecognizer current = recognizer;
        recognizer = null;
        if (current != null) current.destroy();
    }

    private void sendSpeech(ArrayList<String> words, String error) {
        try {
            String text = words == null || words.isEmpty() ? "" : words.get(0);
            JSONObject result = new JSONObject().put("text", text);
            if (words != null && words.size() > 1) {
                result.put("alternatives", new JSONArray(words.subList(1, Math.min(words.size(), 4))));
            }
            if (error != null) result.put("error", error);
            postSpeech(result.toString());
        } catch (JSONException ignored) {
            postSpeech("{\"error\":\"voiceUnavailable\"}");
        }
    }

    private void postSpeech(String message) {
        if (channel == null || !channelReady) return;
        try {
            channel.postMessage(new WebMessage(message));
        } catch (IllegalStateException ignored) {
            closeChannel();
        }
    }

    private void closeChannel() {
        pendingSpeechLocale = null;
        releaseRecognizer();
        if (channel != null) channel.close();
        channel = null;
        channelReady = false;
    }

    @Override protected void onActivityResult(int code, int status, Intent data) {
        super.onActivityResult(code, status, data);
        if (code == PICK_FILE && picker != null) {
            Uri[] result = WebChromeClient.FileChooserParams.parseResult(status, data);
            if (captureUri != null) {
                revokeUriPermission(captureUri, Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
                if (status == RESULT_OK && captureFile.length() > 0) result = new Uri[]{captureUri};
                else captureFile.delete();
                captureUri = null;
                captureFile = null;
            }
            picker.onReceiveValue(result);
            picker = null;
        }
    }

    @Override public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) startPendingSpeech();
    }

    @Override protected void onPause() {
        releaseRecognizer();
        super.onPause();
    }

    @Override protected void onDestroy() {
        closeChannel();
        if (pendingPermission != null) pendingPermission.deny();
        if (pendingLocation != null) pendingLocation.invoke(locationOrigin, false, false);
        if (picker != null) picker.onReceiveValue(null);
        web.destroy();
        super.onDestroy();
    }
}
