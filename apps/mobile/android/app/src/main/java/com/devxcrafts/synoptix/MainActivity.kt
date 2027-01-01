package com.devxcrafts.synoptix

import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(Modifier.fillMaxSize()) {
                    SynoptixMobileApp()
                }
            }
        }
    }
}

private val client = OkHttpClient.Builder()
    .callTimeout(120, TimeUnit.SECONDS)
    .build()

private fun get(url: String): String {
    val req = Request.Builder().url(url).get().build()
    client.newCall(req).execute().use { resp ->
        val body = resp.body?.string().orEmpty()
        if (!resp.isSuccessful) error("HTTP ${resp.code}: $body")
        return body
    }
}

private fun postJson(url: String, json: String): String {
    val req = Request.Builder().url(url).post(json.toRequestBody("application/json".toMediaType())).build()
    client.newCall(req).execute().use { resp ->
        val body = resp.body?.string().orEmpty()
        if (!resp.isSuccessful) error("HTTP ${resp.code}: $body")
        return body
    }
}

@Composable
fun SynoptixMobileApp() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var engineUrl by remember { mutableStateOf("http://10.0.2.2:8000") }
    var status by remember { mutableStateOf("Not connected. Configure a reachable Synoptix engine URL.") }
    var docId by remember { mutableStateOf("") }
    var jobId by remember { mutableStateOf("") }
    var resultText by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            busy = true
            status = "Uploading document..."
            try {
                val name = uri.lastPathSegment?.substringAfterLast('/') ?: "document"
                val bytes = withContext(Dispatchers.IO) {
                    context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                } ?: error("Could not read selected file")
                val body = MultipartBody.Builder().setType(MultipartBody.FORM)
                    .addFormDataPart("file", name, bytes.toRequestBody("application/octet-stream".toMediaType()))
                    .build()
                val req = Request.Builder().url("${engineUrl.trimEnd('/')}/api/v1/documents").post(body).build()
                val respText = withContext(Dispatchers.IO) {
                    client.newCall(req).execute().use { r ->
                        val b = r.body?.string().orEmpty()
                        if (!r.isSuccessful) error("HTTP ${r.code}: $b")
                        b
                    }
                }
                val obj = JSONObject(respText)
                docId = obj.optString("document_id", obj.optString("id"))
                status = "Uploaded document $docId"
            } catch (e: Exception) {
                status = "Upload failed: ${e.message}"
            } finally {
                busy = false
            }
        }
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text("Synoptix", style = MaterialTheme.typography.headlineSmall)
        Text(
            "Connects to a real Synoptix extraction engine. Offline/on-device extraction is not available in this build.",
            style = MaterialTheme.typography.bodySmall
        )
        OutlinedTextField(
            value = engineUrl,
            onValueChange = { engineUrl = it },
            label = { Text("Engine URL") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(enabled = !busy, onClick = {
                scope.launch {
                    busy = true
                    try {
                        status = withContext(Dispatchers.IO) { get("${engineUrl.trimEnd('/')}/api/v1/health") }
                    } catch (e: Exception) {
                        status = "Health check failed: ${e.message}"
                    } finally {
                        busy = false
                    }
                }
            }) { Text("Check health") }
            OutlinedButton(enabled = !busy, onClick = { picker.launch(arrayOf("image/*", "application/pdf")) }) {
                Text("Upload")
            }
        }
        if (docId.isNotBlank()) Text("Document: $docId", style = MaterialTheme.typography.bodySmall)
        Button(enabled = !busy && docId.isNotBlank(), onClick = {
            scope.launch {
                busy = true
                status = "Creating extraction..."
                try {
                    val payload = JSONObject().put("document_id", docId).put("extraction_type", "auto").toString()
                    val resp = withContext(Dispatchers.IO) { postJson("${engineUrl.trimEnd('/')}/api/v1/extractions", payload) }
                    jobId = JSONObject(resp).optString("job_id", JSONObject(resp).optString("id"))
                    status = "Job: $jobId"
                } catch (e: Exception) {
                    status = "Extraction failed: ${e.message}"
                } finally {
                    busy = false
                }
            }
        }) { Text("Start extraction") }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(enabled = !busy && jobId.isNotBlank(), onClick = {
                scope.launch {
                    busy = true
                    try {
                        status = withContext(Dispatchers.IO) { get("${engineUrl.trimEnd('/')}/api/v1/extractions/$jobId") }
                    } catch (e: Exception) {
                        status = "Status failed: ${e.message}"
                    } finally {
                        busy = false
                    }
                }
            }) { Text("Refresh job") }
            OutlinedButton(enabled = !busy && jobId.isNotBlank(), onClick = {
                scope.launch {
                    busy = true
                    try {
                        resultText = withContext(Dispatchers.IO) { get("${engineUrl.trimEnd('/')}/api/v1/extractions/$jobId/result") }
                        status = "Result loaded."
                    } catch (e: Exception) {
                        status = "Result failed: ${e.message}"
                    } finally {
                        busy = false
                    }
                }
            }) { Text("Load result") }
        }
        Text("Status")
        OutlinedTextField(status, {}, modifier = Modifier.fillMaxWidth(), minLines = 2, readOnly = true)
        Text("Result (engine JSON)")
        OutlinedTextField(resultText, {}, modifier = Modifier.fillMaxWidth(), minLines = 10, readOnly = true)
    }
}
