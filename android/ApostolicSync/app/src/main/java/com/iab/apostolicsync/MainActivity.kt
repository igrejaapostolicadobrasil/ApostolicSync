
package com.iab.apostolicsync

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import java.io.File
import java.io.FileOutputStream
import java.security.MessageDigest
import android.os.Bundle
import android.view.View
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.animation.core.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit

private const val UPDATE_API_BASE = "https://apostolicsync-api.onrender.com/api/updates/android?current_version="
private const val DOWNLOADS_URL = "https://apostolicsync-api.onrender.com/downloads"

private data class UpdateInfo(
    val currentVersion: String,
    val version: String,
    val description: String,
    val downloadUrl: String,
    val sha256: String,
    val mandatory: Boolean
)

private val DefaultAccent = Color(0xFF80C878)
private val BackgroundBlack = Color(0xFF000000)
private val BorderColor = Color(0xFF242424)
private val MutedColor = Color(0xFF888888)
private val ErrorColor = Color(0xFFE65A5A)
private val WarningColor = Color(0xFFE6B85C)

private val PresetColors = listOf(
    "#80C878", "#4488FF", "#B06CFF", "#FF9F43", "#FF5C8A",
    "#E65A5A", "#35C9B5", "#F0C75E", "#FFFFFF", "#AAAAAA"
)

private fun parseAccentColor(value: String): Color? {
    return try {
        val hex = value.trim().removePrefix("#")
        if (!hex.matches(Regex("^[0-9a-fA-F]{6}$"))) return null
        Color(android.graphics.Color.parseColor("#$hex"))
    } catch (_: Exception) {
        null
    }
}

private fun darkColors(accent: Color) = darkColorScheme(
    primary = accent,
    onPrimary = Color.Black,
    secondary = accent,
    onSecondary = Color.Black,
    background = BackgroundBlack,
    onBackground = Color.White,
    surface = BackgroundBlack,
    onSurface = Color.White,
    surfaceVariant = Color(0xFF101010),
    onSurfaceVariant = MutedColor,
    outline = BorderColor,
    outlineVariant = BorderColor,
    error = ErrorColor
)

class MainActivity : ComponentActivity() {

    @Suppress("DEPRECATION")
    private fun enableImmersiveMode() {
        window.decorView.systemUiVisibility = (
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        or View.SYSTEM_UI_FLAG_FULLSCREEN
                        or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        or View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                )
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        window.statusBarColor = android.graphics.Color.BLACK
        window.navigationBarColor = android.graphics.Color.BLACK

        enableImmersiveMode()

        window.decorView.setOnSystemUiVisibilityChangeListener {
            enableImmersiveMode()
        }

        setContent {
            Box(modifier = Modifier.fillMaxSize()) {
                ApostolicSyncScreen(applicationContext)
                ApostolicSyncSplash()
            }
        }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) enableImmersiveMode()
    }
}

@Composable
private fun ApostolicSyncSplash() {
    var alpha by remember { mutableStateOf(1f) }

    LaunchedEffect(Unit) {
        delay(1_500L)

        val durationNanos = 500_000_000L
        val start = withFrameNanos { it }

        while (alpha > 0f) {
            val elapsed = withFrameNanos { it } - start
            alpha = (1f - elapsed.toFloat() / durationNanos).coerceIn(0f, 1f)
        }
    }

    if (alpha > 0f) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .graphicsLayer { this.alpha = alpha }
                .background(Color.Black),
            contentAlignment = Alignment.Center
        ) {
            Image(
                painter = painterResource(id = R.drawable.apostolicsync_icon),
                contentDescription = "ApostolicSync",
                contentScale = ContentScale.Fit,
                modifier = Modifier.size(148.dp)
            )
        }
    }
}
@Composable
fun ApostolicSyncScreen(context: Context) {
    val preferences = remember {
        context.getSharedPreferences("apostolicsync", Context.MODE_PRIVATE)
    }

    var serverUrl by remember {
        mutableStateOf(preferences.getString("server_url", "") ?: "")
    }
    var accentHex by remember {
        mutableStateOf(preferences.getString("accent_color", "#80C878") ?: "#80C878")
    }
    var colorDraft by remember { mutableStateOf(accentHex) }
    var accentColor by remember {
        mutableStateOf(parseAccentColor(accentHex) ?: DefaultAccent)
    }

    var showSettings by remember { mutableStateOf(false) }
    var autoUpdateCheck by remember {
        mutableStateOf(preferences.getBoolean("auto_update_check", true))
    }
    var isCheckingUpdates by remember { mutableStateOf(false) }
    var isDownloadingUpdate by remember { mutableStateOf(false) }
    var updateStatus by remember { mutableStateOf("") }
    var updateDialogData by remember { mutableStateOf<UpdateInfo?>(null) }
    var isConnected by remember { mutableStateOf(false) }
    var isConnecting by remember { mutableStateOf(false) }
    var isSending by remember { mutableStateOf(false) }
    var connectionError by remember { mutableStateOf(false) }

    var author by remember { mutableStateOf("") }
    var music by remember { mutableStateOf("") }
    var secondMusic by remember { mutableStateOf("") }

    var isMedley by remember { mutableStateOf(false) }
    var unknownAuthor by remember { mutableStateOf(false) }

    var serviceId by remember { mutableStateOf<Int?>(null) }
    var feedback by remember { mutableStateOf("") }

    val scope = rememberCoroutineScope()
    val refreshMutex = remember { Mutex() }

    val httpClient = remember {
        OkHttpClient.Builder()
            .connectTimeout(5, TimeUnit.SECONDS)
            .readTimeout(0, TimeUnit.MILLISECONDS)
            .pingInterval(10, TimeUnit.SECONDS)
            .build()
    }

    fun normalizedAddress(): String {
        var address = serverUrl.trim().trimEnd('/')
        if (!address.startsWith("http://") && !address.startsWith("https://")) {
            address = "http://$address"
        }
        return address
    }

    suspend fun checkForUpdates(manual: Boolean) {
        if (isCheckingUpdates) return
        isCheckingUpdates = true
        if (manual) updateStatus = "Verificando atualizações..."

        try {
            val installedVersion = getInstalledAppVersion(context)
            val updateUrl = UPDATE_API_BASE + Uri.encode(installedVersion)
            val response = getUpdateJson(updateUrl)
            if (response.optBoolean("update_available")) {
                val release = response.optJSONObject("release")
                val downloadPath = release?.optString("download_url", "").orEmpty()
                val expectedHash = release?.optString("sha256", "").orEmpty()

                if (downloadPath.isBlank() ||
                    !expectedHash.matches(Regex("^[a-fA-F0-9]{64}$"))
                ) {
                    throw Exception("Endereço ou SHA-256 inválido na API.")
                }

                val absoluteDownloadUrl = URL(
                    URL("https://apostolicsync-api.onrender.com/"),
                    downloadPath
                ).toString()

                val downloadUri = Uri.parse(absoluteDownloadUrl)

                if (downloadUri.scheme != "https" ||
                    downloadUri.host != "apostolicsync-api.onrender.com"
                ) {
                    throw Exception("Endereço de download não autorizado.")
                }

                updateDialogData = UpdateInfo(
                    currentVersion = installedVersion,
                    version = release?.optString(
                        "version",
                        response.optString("latest_version", "Desconhecida")
                    ) ?: "Desconhecida",
                    description = release?.optString(
                        "description",
                        "Não foram informadas novidades."
                    ) ?: "Não foram informadas novidades.",
                    downloadUrl = absoluteDownloadUrl,
                    sha256 = expectedHash,
                    mandatory = release?.optBoolean("mandatory", false) ?: false
                )
                updateStatus = ""
            } else if (manual) {
                updateStatus = "O ApostolicSync já está atualizado."
            }
        } catch (_: Exception) {
            if (manual) {
                updateStatus = "Não foi possível consultar atualizações. Tente novamente."
            }
        } finally {
            isCheckingUpdates = false
        }
    }

    fun applyAccentColor(value: String): Boolean {
        val normalized = value.trim().uppercase()
        val parsed = parseAccentColor(normalized) ?: return false

        accentHex = normalized
        colorDraft = normalized
        accentColor = parsed

        preferences.edit().putString("accent_color", normalized).apply()
        return true
    }

    suspend fun refreshActiveService(): Boolean {
        return refreshMutex.withLock {
            try {
                val response = getJson("${normalizedAddress()}/services/active")
                serviceId = if (response.optBoolean("active")) {
                    response.getJSONObject("service").getInt("id")
                } else null
                true
            } catch (_: Exception) {
                serviceId = null
                false
            }
        }
    }

    suspend fun connectToServer(): Boolean {
        if (serverUrl.isBlank()) {
            feedback = "Informe o endereço do servidor."
            return false
        }

        isConnecting = true
        feedback = ""

        return try {
            val address = normalizedAddress()
            getJson("$address/")

            val activeResponse = getJson("$address/services/active")
            serviceId = if (activeResponse.optBoolean("active")) {
                activeResponse.getJSONObject("service").getInt("id")
            } else null

            preferences.edit().putString("server_url", serverUrl.trim()).apply()

            connectionError = false
            isConnected = true
            feedback = "Conexão estabelecida."
            true
        } catch (_: Exception) {
            isConnected = false
            connectionError = true
            serviceId = null
            feedback = "Não foi possível conectar. Verifique o endereço e o servidor."
            false
        } finally {
            isConnecting = false
        }
    }

    LaunchedEffect(autoUpdateCheck) {
        if (autoUpdateCheck) {
            checkForUpdates(manual = false)
        }
    }

    LaunchedEffect(feedback) {
        if (
            feedback == "Enviado com sucesso!" ||
            feedback == "Conexão estabelecida." ||
            feedback == "Cor salva com sucesso!"
        ) {
            delay(10_000)
            if (
                feedback == "Enviado com sucesso!" ||
                feedback == "Conexão estabelecida." ||
                feedback == "Cor salva com sucesso!"
            ) feedback = ""
        }
    }

    LaunchedEffect(isConnected, serverUrl) {
        if (!isConnected) return@LaunchedEffect

        val address = normalizedAddress()
        val websocketAddress = when {
            address.startsWith("https://") ->
                address.replaceFirst("https://", "wss://") + "/ws"
            else ->
                address.replaceFirst("http://", "ws://") + "/ws"
        }

        var currentSocket: WebSocket? = null

        try {
            while (isActive) {
                val connectionClosed = CompletableDeferred<Unit>()
                val request = Request.Builder().url(websocketAddress).build()

                currentSocket = httpClient.newWebSocket(
                    request,
                    object : WebSocketListener() {
                        override fun onOpen(webSocket: WebSocket, response: Response) {
                            scope.launch {
                                connectionError = false
                                refreshActiveService()
                            }
                        }

                        override fun onMessage(webSocket: WebSocket, text: String) {
                            try {
                                val event = JSONObject(text)
                                val eventType = event.optString("type")
                                if (eventType == "service_opened" || eventType == "service_closed") {
                                    scope.launch { refreshActiveService() }
                                }
                            } catch (_: Exception) {
                            }
                        }

                        override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                            scope.launch {
                                connectionError = true
                                serviceId = null
                            }
                            if (!connectionClosed.isCompleted) connectionClosed.complete(Unit)
                        }

                        override fun onFailure(
                            webSocket: WebSocket,
                            error: Throwable,
                            response: Response?
                        ) {
                            scope.launch {
                                connectionError = true
                                serviceId = null
                            }
                            if (!connectionClosed.isCompleted) connectionClosed.complete(Unit)
                        }
                    }
                )

                connectionClosed.await()
                currentSocket?.cancel()
                currentSocket = null

                if (isActive) {
                    connectionError = true
                    serviceId = null
                    delay(3000)
                }
            }
        } finally {
            currentSocket?.cancel()
        }
    }

    LaunchedEffect(isConnected, serverUrl) {
        if (!isConnected) return@LaunchedEffect

        while (isActive) {
            try {
                getJson("${normalizedAddress()}/services/active")
            } catch (_: Exception) {
                connectionError = true
                serviceId = null
            }
            delay(2000)
        }
    }

    DisposableEffect(Unit) {
        onDispose {
            httpClient.dispatcher.cancelAll()
            httpClient.connectionPool.evictAll()
            httpClient.cache?.close()
        }
    }

    MaterialTheme(colorScheme = darkColors(accentColor)) {
        Surface(modifier = Modifier.fillMaxSize(), color = BackgroundBlack) {
            Box(modifier = Modifier.fillMaxSize()) {
                SoftGlassBackground(accentColor)
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .verticalScroll(rememberScrollState())
                        .padding(horizontal = 24.dp, vertical = 22.dp)
                ) {
                updateDialogData?.let { update ->
                    AlertDialog(
                        onDismissRequest = {
                            if (!update.mandatory && !isDownloadingUpdate) {
                                updateDialogData = null
                            }
                        },
                        title = { Text("Atualização disponível") },
                        text = {
                            Column {
                                Text(
                                    "Versão instalada: ${update.currentVersion}\n" +
                                    "Nova versão: ${update.version}\n\n" +
                                    "Novidades:\n${update.description}"
                                )

                                Text(
                                    if (update.mandatory) {
                                        "Esta atualização é obrigatória."
                                    } else {
                                        "Esta atualização é opcional."
                                    },
                                    color = MutedColor
                                )

                                if (isDownloadingUpdate) {
                                    Spacer(modifier = Modifier.height(14.dp))
                                    CircularProgressIndicator(color = accentColor)
                                    Text(
                                        "Baixando e verificando APK...",
                                        color = MutedColor
                                    )
                                }
                            }
                        },
                        confirmButton = {
                            TextButton(
                                enabled = !isDownloadingUpdate,
                                onClick = {
                                    scope.launch {
                                        val selectedUpdate = updateDialogData
                                            ?: return@launch

                                        isDownloadingUpdate = true

                                        try {
                                            if (!ensureUpdateInstallPermission(context)) {
                                                updateStatus =
                                                    "Autorize a instalação nas configurações e tente novamente."
                                                return@launch
                                            }

                                            val apkFile = downloadAndVerifyUpdate(
                                                context,
                                                selectedUpdate
                                            )

                                            openUpdateInstaller(context, apkFile)
                                            updateDialogData = null
                                            updateStatus =
                                                "APK verificado. Confirme a instalação na tela do Android."
                                        } catch (error: Exception) {
                                            updateStatus =
                                                "Falha na atualização: ${error.message ?: "erro desconhecido"}"
                                        } finally {
                                            isDownloadingUpdate = false
                                        }
                                    }
                                }
                            ) {
                                Text(
                                    if (isDownloadingUpdate) "Aguarde..."
                                    else "Baixar e instalar",
                                    color = accentColor
                                )
                            }
                        },
                        dismissButton = {
                            TextButton(
                                enabled = !update.mandatory && !isDownloadingUpdate,
                                onClick = { updateDialogData = null }
                            ) {
                                Text("Depois", color = MutedColor)
                            }
                        },
                        containerColor = Color(0xFF151515),
                        titleContentColor = Color.White,
                        textContentColor = MutedColor
                    )
                }

                // CABEÇALHO COM LOGO
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                        modifier = Modifier.weight(1f)
                    ) {
                        Image(
                            painter = painterResource(id = R.drawable.apostolicsync_icon),
                            contentDescription = "Logo ApostolicSync",
                            contentScale = ContentScale.Fit,
                            modifier = Modifier
                                .size(52.dp)
                        )

                        Column {
                            Text(
                                text = "ApostolicSync",
                                fontSize = 27.sp,
                                fontWeight = FontWeight.Bold,
                                color = Color.White
                            )
                            Text(
                                text = "SISTEMA LOCAL",
                                fontSize = 10.sp,
                                fontWeight = FontWeight.Bold,
                                letterSpacing = 2.sp,
                                color = MutedColor
                            )
                        }
                    }

                    TextButton(
                        onClick = {
                            showSettings = !showSettings
                            colorDraft = accentHex
                            feedback = ""
                        }
                    ) {
                        Text(
                            text = if (showSettings) "← Voltar" else "⚙",
                            color = accentColor,
                            fontSize = if (showSettings) 14.sp else 25.sp,
                            fontWeight = FontWeight.Bold
                        )
                    }
                }

                Spacer(modifier = Modifier.height(28.dp))

                if (showSettings) {
                    SectionTitle("Configurações", accentColor)
                    Spacer(modifier = Modifier.height(22.dp))

                    SettingsCard {
                        SectionTitle("Conexão", accentColor)
                        Spacer(modifier = Modifier.height(10.dp))

                        Text(
                            text = "Servidor local",
                            color = Color.White,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                        Spacer(modifier = Modifier.height(6.dp))

                        Text(
                            text = "Informe o endereço do computador que está executando o servidor ApostolicSync.",
                            color = MutedColor,
                            fontSize = 12.sp,
                            lineHeight = 18.sp
                        )
                        Spacer(modifier = Modifier.height(18.dp))

                        AccentTextField(
                            value = serverUrl,
                            onValueChange = {
                                serverUrl = it
                                preferences.edit().putString("server_url", it).apply()
                            },
                            label = "Endereço do servidor",
                            placeholder = "http://192.168.0.105:8000",
                            accent = accentColor,
                            keyboardType = KeyboardType.Uri
                        )
                        Spacer(modifier = Modifier.height(14.dp))

                        Button(
                            onClick = { scope.launch { connectToServer() } },
                            enabled = !isConnecting,
                            modifier = Modifier.fillMaxWidth().height(48.dp),
                            colors = ButtonDefaults.buttonColors(
                                containerColor = accentColor,
                                contentColor = Color.Black
                            ),
                            shape = RoundedCornerShape(10.dp)
                        ) {
                            Text(
                                if (isConnecting) "Conectando..." else "Conectar ao servidor",
                                fontWeight = FontWeight.Bold
                            )
                        }

                        if (isConnected) {
                            Spacer(modifier = Modifier.height(12.dp))
                            OutlinedButton(
                                onClick = {
                                    isConnected = false
                                    connectionError = false
                                    serviceId = null
                                    feedback = "Desconectado."
                                },
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(10.dp),
                                colors = ButtonDefaults.outlinedButtonColors(contentColor = ErrorColor)
                            ) {
                                Text("Desconectar")
                            }
                        }

                        Spacer(modifier = Modifier.height(12.dp))
                        ConnectionStatus(isConnected, connectionError, accentColor)
                    }

                    Spacer(modifier = Modifier.height(18.dp))

                    SettingsCard {
                        SectionTitle("Atualizações", accentColor)
                        Spacer(modifier = Modifier.height(8.dp))

                        Text(
                            "Verifique novas versões do ApostolicSync pela internet.",
                            color = MutedColor,
                            fontSize = 12.sp,
                            lineHeight = 18.sp
                        )

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Text(
                                "Buscar atualizações automaticamente",
                                color = Color.White,
                                fontSize = 13.sp,
                                modifier = Modifier.weight(1f)
                            )
                            Switch(
                                checked = autoUpdateCheck,
                                onCheckedChange = {
                                    autoUpdateCheck = it
                                    preferences.edit()
                                        .putBoolean("auto_update_check", it)
                                        .apply()
                                },
                                colors = SwitchDefaults.colors(
                                    checkedThumbColor = Color.Black,
                                    checkedTrackColor = accentColor
                                )
                            )
                        }

                        Spacer(modifier = Modifier.height(8.dp))

                        OutlinedButton(
                            onClick = {
                                scope.launch { checkForUpdates(manual = true) }
                            },
                            enabled = !isCheckingUpdates,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                if (isCheckingUpdates) "Verificando..." else "Buscar atualizações",
                                color = accentColor
                            )
                        }

                        if (updateStatus.isNotBlank()) {
                            Text(
                                updateStatus,
                                color = MutedColor,
                                fontSize = 12.sp
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(18.dp))

                    SettingsCard {
                        SectionTitle("Aparência", accentColor)
                        Spacer(modifier = Modifier.height(10.dp))

                        Text(
                            text = "Cor de destaque",
                            color = Color.White,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                        Spacer(modifier = Modifier.height(6.dp))

                        Text(
                            text = "Escolha a cor utilizada nos botões, indicadores e textos de destaque.",
                            color = MutedColor,
                            fontSize = 12.sp,
                            lineHeight = 18.sp
                        )
                        Spacer(modifier = Modifier.height(18.dp))

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(12.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            PresetColors.forEach { hex ->
                                val color = parseAccentColor(hex) ?: DefaultAccent
                                Box(
                                    modifier = Modifier
                                        .size(29.dp)
                                        .clip(CircleShape)
                                        .background(color)
                                        .border(
                                            width = if (accentHex == hex) 3.dp else 1.dp,
                                            color = if (accentHex == hex) Color.White else BorderColor,
                                            shape = CircleShape
                                        )
                                        .clickable {
                                            applyAccentColor(hex)
                                            feedback = "Cor salva com sucesso!"
                                        }
                                )
                            }
                        }

                        Spacer(modifier = Modifier.height(18.dp))

                        AccentTextField(
                            value = colorDraft,
                            onValueChange = { colorDraft = it },
                            label = "Código hexadecimal",
                            placeholder = "#80C878",
                            accent = accentColor,
                            keyboardType = KeyboardType.Ascii
                        )
                        Spacer(modifier = Modifier.height(12.dp))

                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(30.dp)
                                    .clip(CircleShape)
                                    .background(accentColor)
                                    .border(1.dp, Color.White.copy(alpha = 0.35f), CircleShape)
                            )
                            Text(
                                text = "Pré-visualização da cor",
                                color = MutedColor,
                                fontSize = 12.sp
                            )
                        }

                        Spacer(modifier = Modifier.height(16.dp))

                        Button(
                            onClick = {
                                if (!applyAccentColor(colorDraft)) {
                                    feedback = "Código inválido. Utilize o formato #80C878."
                                } else {
                                    feedback = "Cor salva com sucesso!"
                                }
                            },
                            modifier = Modifier.fillMaxWidth().height(46.dp),
                            colors = ButtonDefaults.buttonColors(
                                containerColor = accentColor,
                                contentColor = Color.Black
                            ),
                            shape = RoundedCornerShape(10.dp)
                        ) {
                            Text("Salvar aparência", fontWeight = FontWeight.Bold)
                        }

                        TextButton(
                            onClick = {
                                applyAccentColor("#80C878")
                                feedback = "Cor salva com sucesso!"
                            },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text("Restaurar cor padrão", color = MutedColor, fontSize = 12.sp)
                        }
                    }

                    Spacer(modifier = Modifier.height(18.dp))
                    Text(
                        text = "As configurações ficam salvas neste dispositivo.",
                        color = MutedColor,
                        fontSize = 11.sp,
                        modifier = Modifier.align(Alignment.CenterHorizontally)
                    )

                    if (feedback.isNotBlank()) {
                        Spacer(modifier = Modifier.height(14.dp))
                        Text(
                            text = feedback,
                            color = if (
                                feedback.contains("sucesso") ||
                                feedback.contains("estabelecida")
                            ) accentColor else ErrorColor,
                            fontSize = 12.sp
                        )
                    }
                } else {
                    ConnectionStatus(isConnected, connectionError, accentColor)
                    Spacer(modifier = Modifier.height(30.dp))

                    SectionTitle("Bem vindo!", accentColor)
                    Spacer(modifier = Modifier.height(14.dp))

                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        verticalArrangement = Arrangement.spacedBy(0.dp)
                    ) {
                        Text(
                            text = "Digite sua música e o autor",
                            color = Color.White,
                            fontSize = 108.sp,
                            fontWeight = FontWeight.ExtraBold,
                            lineHeight = 90.sp
                        )
                    }

                    Spacer(modifier = Modifier.height(28.dp))

                    if (!isConnected) {
                        SettingsCard {
                            Text(
                                text = "Servidor não conectado",
                                color = Color.White,
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 14.sp
                            )
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = "Acesse as configurações para informar o endereço do servidor e estabelecer a conexão.",
                                color = MutedColor,
                                fontSize = 12.sp,
                                lineHeight = 18.sp
                            )
                            Spacer(modifier = Modifier.height(12.dp))
                            Button(
                                onClick = { showSettings = true },
                                modifier = Modifier.fillMaxWidth(),
                                colors = ButtonDefaults.buttonColors(
                                    containerColor = accentColor,
                                    contentColor = Color.Black
                                ),
                                shape = RoundedCornerShape(10.dp)
                            ) {
                                Text("Abrir configurações", fontWeight = FontWeight.Bold)
                            }
                        }
                        Spacer(modifier = Modifier.height(20.dp))
                    }

                    AccentTextField(
                        value = music,
                        onValueChange = { music = it },
                        label = "Música ou trecho",
                        placeholder = "Digite o título ou um trecho da letra",
                        accent = accentColor,
                        enabled = isConnected && !connectionError,
                        singleLine = false,
                        minLines = 2,
                        maxLines = 4
                    )

                    Spacer(modifier = Modifier.height(12.dp))

                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(
                            checked = isMedley,
                            onCheckedChange = {
                                isMedley = it
                                if (!it) secondMusic = ""
                            },
                            enabled = isConnected && !connectionError,
                            colors = CheckboxDefaults.colors(
                                checkedColor = accentColor,
                                checkmarkColor = Color.Black,
                                uncheckedColor = MutedColor
                            )
                        )
                        Text("É um medley?", color = Color.White, fontSize = 14.sp)
                    }

                    if (isMedley) {
                        Spacer(modifier = Modifier.height(8.dp))
                        AccentTextField(
                            value = secondMusic,
                            onValueChange = { secondMusic = it },
                            label = "Segunda música ou trecho",
                            placeholder = "Digite o segundo título ou trecho",
                            accent = accentColor,
                            enabled = isConnected && !connectionError,
                            singleLine = false,
                            minLines = 2,
                            maxLines = 4
                        )
                    }

                    Spacer(modifier = Modifier.height(20.dp))

                    AccentTextField(
                        value = author,
                        onValueChange = { author = it },
                        label = "Autor",
                        placeholder = "Nome do autor ou cantor",
                        accent = accentColor,
                        enabled = isConnected && !connectionError && !unknownAuthor
                    )

                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(
                            checked = unknownAuthor,
                            onCheckedChange = {
                                unknownAuthor = it
                                if (it) author = ""
                            },
                            enabled = isConnected && !connectionError,
                            colors = CheckboxDefaults.colors(
                                checkedColor = accentColor,
                                checkmarkColor = Color.Black,
                                uncheckedColor = MutedColor
                            )
                        )
                        Text("Não sei informar", color = Color.White, fontSize = 14.sp)
                    }

                    Spacer(modifier = Modifier.height(24.dp))

                    Button(
                        onClick = {
                            if (music.isBlank()) {
                                feedback = "Informe a música ou o trecho."
                                return@Button
                            }
                            if (isMedley && secondMusic.isBlank()) {
                                feedback = "Informe a segunda música ou trecho."
                                return@Button
                            }
                            if (!unknownAuthor && author.isBlank()) {
                                feedback = "Informe o autor ou marque 'Não sei informar'."
                                return@Button
                            }

                            scope.launch {
                                isSending = true
                                feedback = ""

                                try {
                                    val activeResponse = getJson("${normalizedAddress()}/services/active")
                                    val currentServiceId =
                                        if (activeResponse.optBoolean("active")) {
                                            activeResponse.getJSONObject("service").getInt("id")
                                        } else null

                                    if (currentServiceId == null) {
                                        serviceId = null
                                        feedback = "Não há culto aberto no momento."
                                        return@launch
                                    }

                                    serviceId = currentServiceId

                                    val body = JSONObject().apply {
                                        put("service_id", currentServiceId)
                                        put("title", music.trim())
                                        put("singer", if (unknownAuthor) "" else author.trim())
                                        put("is_medley", isMedley)
                                        put(
                                            "second_title",
                                            if (isMedley) secondMusic.trim() else JSONObject.NULL
                                        )
                                    }

                                    postJson("${normalizedAddress()}/songs", body)

                                    author = ""
                                    music = ""
                                    secondMusic = ""
                                    isMedley = false
                                    unknownAuthor = false
                                    feedback = "Enviado com sucesso!"
                                } catch (e: Exception) {
                                    feedback = when {
                                        e.message?.contains("HTTP 409") == true ->
                                            "Este culto já foi encerrado. Aguarde outro."
                                        e.message?.contains("HTTP 422") == true ->
                                            "Os dados enviados são inválidos. Confira os campos."
                                        else ->
                                            "Falha na conexão ou no envio. Verifique o servidor."
                                    }

                                    try {
                                        getJson("${normalizedAddress()}/")
                                    } catch (_: Exception) {
                                        connectionError = true
                                        serviceId = null
                                    }
                                } finally {
                                    isSending = false
                                }
                            }
                        },
                        enabled = isConnected && !connectionError && !isSending,
                        modifier = Modifier.fillMaxWidth().height(52.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = accentColor,
                            contentColor = Color.Black,
                            disabledContainerColor = Color(0xFF333333),
                            disabledContentColor = MutedColor
                        ),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Text(
                            if (isSending) "Enviando..." else "Enviar música",
                            fontWeight = FontWeight.Bold
                        )
                    }

                    if (connectionError) {
                        Spacer(modifier = Modifier.height(12.dp))
                        OutlinedButton(
                            onClick = { scope.launch { connectToServer() } },
                            enabled = !isConnecting,
                            modifier = Modifier.fillMaxWidth(),
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = accentColor)
                        ) {
                            Text(if (isConnecting) "Verificando..." else "Tentar novamente")
                        }
                    }

                    if (feedback.isNotBlank()) {
                        Spacer(modifier = Modifier.height(14.dp))
                        Text(
                            text = feedback,
                            color = when {
                                feedback == "Enviado com sucesso!" -> accentColor
                                feedback.contains("sucesso") -> accentColor
                                else -> ErrorColor
                            },
                            fontWeight = FontWeight.Medium,
                            fontSize = 13.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(30.dp))
                Text(
                    text = "APOSTOLICSYNC",
                    color = Color(0xFF444444),
                    fontSize = 9.sp,
                    letterSpacing = 2.sp,
                    modifier = Modifier.align(Alignment.CenterHorizontally)
                )
                Spacer(modifier = Modifier.height(10.dp))
                }
            }
        }
    }
}

@Composable
private fun SoftGlassBackground(accent: Color) {
    val infiniteTransition = rememberInfiniteTransition(label = "softGlass")
    val upperGlowAlpha by infiniteTransition.animateFloat(
        initialValue = 0.18f,
        targetValue = 0.62f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 2_500),
            repeatMode = RepeatMode.Reverse
        ),
        label = "upperGlowAlpha"
    )
    val lowerGlowAlpha by infiniteTransition.animateFloat(
        initialValue = 0.58f,
        targetValue = 0.16f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 2_500),
            repeatMode = RepeatMode.Reverse
        ),
        label = "lowerGlowAlpha"
    )

    val outerGlowBrush = remember(accent) {
        Brush.radialGradient(
            colorStops = arrayOf(
                0.00f to accent.copy(alpha = 0.46f),
                0.38f to accent.copy(alpha = 0.25f),
                0.72f to accent.copy(alpha = 0.07f),
                1.00f to Color.Transparent
            )
        )
    }
    val innerGlowBrush = remember(accent) {
        Brush.radialGradient(
            colorStops = arrayOf(
                0.00f to accent.copy(alpha = 0.24f),
                0.42f to accent.copy(alpha = 0.12f),
                0.78f to Color.Transparent,
                1.00f to Color.Transparent
            )
        )
    }

    Box(modifier = Modifier.fillMaxSize()) {
        Box(
            modifier = Modifier
                .align(Alignment.TopStart)
                .offset(x = (-110).dp, y = (-110).dp)
                .size(340.dp)
                .graphicsLayer { alpha = upperGlowAlpha }
        ) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .background(outerGlowBrush)
                    .blur(56.dp)
            )
            Box(
                modifier = Modifier
                    .align(Alignment.Center)
                    .size(240.dp)
                    .background(innerGlowBrush)
                    .blur(34.dp)
            )
        }
        Box(
            modifier = Modifier
                .align(Alignment.BottomEnd)
                .offset(x = 110.dp, y = 110.dp)
                .size(340.dp)
                .graphicsLayer { alpha = lowerGlowAlpha }
        ) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .background(outerGlowBrush)
                    .blur(56.dp)
            )
            Box(
                modifier = Modifier
                    .align(Alignment.Center)
                    .size(240.dp)
                    .background(innerGlowBrush)
                    .blur(34.dp)
            )
        }
    }
}

@Composable
private fun SettingsCard(content: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(Color(0xFF090909))
            .border(1.dp, BorderColor, RoundedCornerShape(14.dp))
            .padding(18.dp),
        content = content
    )
}

@Composable
private fun ConnectionStatus(
    isConnected: Boolean,
    connectionError: Boolean,
    accent: Color
) {
    val statusColor = when {
        !isConnected -> MutedColor
        connectionError -> WarningColor
        else -> accent
    }

    val statusText = when {
        !isConnected -> "Servidor não conectado"
        connectionError -> "Conexão perdida. Tentando reconectar..."
        else -> "Conexão estabelecida"
    }

    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(9.dp)
    ) {
        Box(
            modifier = Modifier.size(9.dp).clip(CircleShape).background(statusColor)
        )
        Text(
            text = statusText,
            color = statusColor,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium
        )
    }
}

@Composable
private fun SectionTitle(title: String, accent: Color) {
    Text(
        text = title.uppercase(),
        color = accent,
        fontSize = 12.sp,
        fontWeight = FontWeight.Bold,
        letterSpacing = 1.5.sp
    )
}

@Composable
private fun AccentTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    placeholder: String,
    accent: Color,
    enabled: Boolean = true,
    singleLine: Boolean = true,
    minLines: Int = 1,
    maxLines: Int = 1,
    keyboardType: KeyboardType = KeyboardType.Text
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text(label) },
        placeholder = { Text(placeholder) },
        enabled = enabled,
        singleLine = singleLine,
        minLines = minLines,
        maxLines = maxLines,
        keyboardOptions = KeyboardOptions(keyboardType = keyboardType),
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(10.dp),
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = accent,
            unfocusedBorderColor = BorderColor,
            focusedLabelColor = accent,
            cursorColor = accent,
            focusedTextColor = Color.White,
            unfocusedTextColor = Color.White,
            focusedPlaceholderColor = MutedColor,
            unfocusedPlaceholderColor = MutedColor,
            disabledBorderColor = BorderColor,
            disabledTextColor = MutedColor,
            disabledLabelColor = MutedColor
        )
    )
}

private suspend fun getJson(address: String): JSONObject {
    return withContext(Dispatchers.IO) {
        val connection = URL(address).openConnection() as HttpURLConnection
        try {
            connection.requestMethod = "GET"
            connection.connectTimeout = 5000
            connection.readTimeout = 5000

            val code = connection.responseCode
            if (code !in 200..299) throw Exception("HTTP $code")

            val response = connection.inputStream.bufferedReader().use { it.readText() }
            JSONObject(response)
        } finally {
            connection.disconnect()
        }
    }
}

private fun getInstalledAppVersion(context: Context): String {
    return context.packageManager
        .getPackageInfo(context.packageName, 0)
        .versionName
        ?: throw IllegalStateException("Não foi possível identificar a versão instalada.")
}
private suspend fun downloadAndVerifyUpdate(
    context: Context,
    update: UpdateInfo
): File {
    return withContext(Dispatchers.IO) {
        val maxBytes = 150L * 1024L * 1024L
        val destination = File(
            context.cacheDir,
            "updates/apostolicsync-update.apk"
        )

        destination.parentFile?.mkdirs()
        if (destination.exists()) destination.delete()

        try {
            val client = OkHttpClient.Builder()
                .connectTimeout(30, TimeUnit.SECONDS)
                .readTimeout(120, TimeUnit.SECONDS)
                .callTimeout(180, TimeUnit.SECONDS)
                .build()

            val request = Request.Builder()
                .url(update.downloadUrl)
                .get()
                .build()

            client.newCall(request).execute().use { response ->
                if (!response.isSuccessful) {
                    throw Exception("Download HTTP ${response.code}")
                }

                val body = response.body
                    ?: throw Exception("Resposta de download vazia.")

                if (body.contentLength() > maxBytes) {
                    throw Exception("APK excede o limite de 150 MB.")
                }

                val digest = MessageDigest.getInstance("SHA-256")
                var totalBytes = 0L

                body.byteStream().use { input ->
                    FileOutputStream(destination).use { output ->
                        val buffer = ByteArray(8192)

                        while (true) {
                            val count = input.read(buffer)
                            if (count == -1) break

                            totalBytes += count

                            if (totalBytes > maxBytes) {
                                throw Exception("APK excede o limite de 150 MB.")
                            }

                            digest.update(buffer, 0, count)
                            output.write(buffer, 0, count)
                        }

                        output.flush()
                    }
                }

                if (totalBytes == 0L) {
                    throw Exception("O APK recebido está vazio.")
                }

                val actualHash = digest.digest().joinToString("") {
                    "%02x".format(it)
                }

                if (!actualHash.equals(update.sha256, ignoreCase = true)) {
                    throw Exception("SHA-256 inválido. APK rejeitado.")
                }
            }

            val packageInfo = context.packageManager.getPackageArchiveInfo(
                destination.absolutePath,
                0
            )

            if (packageInfo?.packageName != "com.iab.apostolicsync") {
                throw Exception("O arquivo não pertence ao ApostolicSync.")
            }

            destination
        } catch (error: Exception) {
            destination.delete()
            throw error
        }
    }
}

private fun ensureUpdateInstallPermission(context: Context): Boolean {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
        return true
    }

    if (context.packageManager.canRequestPackageInstalls()) {
        return true
    }

    val intent = Intent(
        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
        Uri.parse("package:${context.packageName}")
    ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

    context.startActivity(intent)
    return false
}

private fun openUpdateInstaller(context: Context, apkFile: File) {
    val apkUri = FileProvider.getUriForFile(
        context,
        "${context.packageName}.fileprovider",
        apkFile
    )

    val intent = Intent(Intent.ACTION_VIEW).apply {
        setDataAndType(
            apkUri,
            "application/vnd.android.package-archive"
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }

    context.startActivity(intent)
}
private suspend fun getUpdateJson(address: String): JSONObject {
    return withContext(Dispatchers.IO) {
        val connection = URL(address).openConnection() as HttpURLConnection
        try {
            connection.requestMethod = "GET"
            connection.connectTimeout = 20000
            connection.readTimeout = 20000

            val code = connection.responseCode
            if (code !in 200..299) {
                val error = connection.errorStream?.bufferedReader()?.use { it.readText() }
                throw Exception("HTTP $code: ${error ?: "Erro desconhecido"}")
            }

            val response = connection.inputStream.bufferedReader().use { it.readText() }
            JSONObject(response)
        } finally {
            connection.disconnect()
        }
    }
}

private suspend fun postJson(address: String, body: JSONObject) {
    withContext(Dispatchers.IO) {
        val connection = URL(address).openConnection() as HttpURLConnection
        try {
            connection.requestMethod = "POST"
            connection.connectTimeout = 5000
            connection.readTimeout = 5000
            connection.doOutput = true

            connection.setRequestProperty(
                "Content-Type",
                "application/json; charset=UTF-8"
            )

            connection.outputStream.use {
                it.write(body.toString().toByteArray(Charsets.UTF_8))
            }

            val code = connection.responseCode
            if (code !in 200..299) {
                val error = connection.errorStream?.bufferedReader()?.use { it.readText() }
                throw Exception("HTTP $code: ${error ?: "Erro desconhecido"}")
            }
        } finally {
            connection.disconnect()
        }
    }
}






