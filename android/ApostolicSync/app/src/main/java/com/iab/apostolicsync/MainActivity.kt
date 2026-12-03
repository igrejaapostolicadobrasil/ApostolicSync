package com.iab.apostolicsync

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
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

private val AppDarkColors = darkColorScheme(
    primary = Color(0xFFD0D0D0),
    secondary = Color(0xFFAAAAAA),
    background = Color(0xFF121212),
    surface = Color(0xFF1E1E1E),
    onPrimary = Color.Black,
    onBackground = Color.White,
    onSurface = Color.White
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        window.statusBarColor = android.graphics.Color.rgb(18, 18, 18)
        window.navigationBarColor = android.graphics.Color.rgb(18, 18, 18)
        window.decorView.systemUiVisibility = 0

        setContent {
            MaterialTheme(colorScheme = AppDarkColors) {
                ApostolicSyncScreen(applicationContext)
            }
        }
    }
}

@Composable
fun ApostolicSyncScreen(context: Context) {

    val preferences = remember {
        context.getSharedPreferences(
            "apostolicsync",
            Context.MODE_PRIVATE
        )
    }

    var serverUrl by remember {
        mutableStateOf(
            preferences.getString("server_url", "") ?: ""
        )
    }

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

        if (
            !address.startsWith("http://") &&
            !address.startsWith("https://")
        ) {
            address = "http://$address"
        }

        return address
    }

    suspend fun refreshActiveService(): Boolean {
        return refreshMutex.withLock {
            try {
                val response = getJson(
                    "${normalizedAddress()}/services/active"
                )

                serviceId = if (response.optBoolean("active")) {
                    response.getJSONObject("service").getInt("id")
                } else {
                    null
                }

                true
            } catch (e: Exception) {
                serviceId = null
                false
            }
        }
    }

    // Apaga a mensagem de sucesso depois de 10 segundos.
    LaunchedEffect(feedback) {
        if (feedback == "Enviado com sucesso!") {
            delay(10_000)

            if (feedback == "Enviado com sucesso!") {
                feedback = ""
            }
        }
    }

    // Monitoramento contínuo e reconexão automática.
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

                val request = Request.Builder()
                    .url(websocketAddress)
                    .build()

                currentSocket = httpClient.newWebSocket(
                    request,
                    object : WebSocketListener() {

                        override fun onOpen(
                            webSocket: WebSocket,
                            response: Response
                        ) {
                            scope.launch {
                                connectionError = false
                                refreshActiveService()
                            }
                        }

                        override fun onMessage(
                            webSocket: WebSocket,
                            text: String
                        ) {
                            try {
                                val event = JSONObject(text)
                                val eventType = event.optString("type")

                                if (
                                    eventType == "service_opened" ||
                                    eventType == "service_closed"
                                ) {
                                    scope.launch {
                                        refreshActiveService()
                                    }
                                }
                            } catch (_: Exception) {
                                // Ignora mensagens inválidas.
                            }
                        }

                        override fun onClosed(
                            webSocket: WebSocket,
                            code: Int,
                            reason: String
                        ) {
                            scope.launch {
                                connectionError = true
                                serviceId = null
                            }

                            connectionClosed.complete(Unit)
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

                            connectionClosed.complete(Unit)
                        }
                    }
                )

                // Aguarda a conexão ser encerrada ou apresentar falha.
                connectionClosed.await()

                currentSocket?.cancel()
                currentSocket = null

                if (isActive) {
                    connectionError = true
                    serviceId = null

                    // Intervalo entre as tentativas.
                    delay(3000)
                }
            }
        } finally {
            currentSocket?.cancel()
        }
    }
// Verifica continuamente se o servidor continua disponível.
    LaunchedEffect(isConnected, serverUrl) {

        if (!isConnected) return@LaunchedEffect

        while (isActive) {

            try {
                getJson("${normalizedAddress()}/services/active")

            } catch (e: Exception) {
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

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = Color(0xFF121212)
    ) {

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(24.dp),
            verticalArrangement = Arrangement.Center
        ) {

            Text(
                text = "ApostolicSync",
                fontSize = 30.sp,
                fontWeight = FontWeight.Bold,
                color = Color.White
            )

            Spacer(modifier = Modifier.height(8.dp))

            if (!isConnected) {

                Text(
                    text = "Conexão com o servidor",
                    color = Color.LightGray,
                    fontSize = 15.sp
                )

                Spacer(modifier = Modifier.height(28.dp))

                OutlinedTextField(
                    value = serverUrl,
                    onValueChange = {
                        serverUrl = it

                        preferences.edit()
                            .putString("server_url", it)
                            .apply()
                    },
                    label = { Text("Endereço do servidor") },
                    placeholder = {
                        Text("http://192.168.0.105:8000")
                    },
                    keyboardOptions = KeyboardOptions(
                        keyboardType = KeyboardType.Uri
                    ),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )

                Spacer(modifier = Modifier.height(16.dp))

                Button(
                    onClick = {
                        scope.launch {

                            val address = normalizedAddress()

                            if (address.isBlank()) {
                                feedback = "Informe o endereço do servidor."
                                return@launch
                            }

                            isConnecting = true
                            feedback = ""

                            try {
                                getJson("$address/")

                                val activeResponse = getJson(
                                    "$address/services/active"
                                )

                                serviceId =
                                    if (activeResponse.optBoolean("active")) {
                                        activeResponse
                                            .getJSONObject("service")
                                            .getInt("id")
                                    } else {
                                        null
                                    }

                                connectionError = false
                                isConnected = true
                                feedback = ""

                            } catch (e: Exception) {
                                isConnected = false
                                connectionError = true

                                feedback =
                                    "Não foi possível estabelecer conexão. Verifique o endereço e a disponibilidade do servidor."

                            } finally {
                                isConnecting = false
                            }
                        }
                    },
                    enabled = !isConnecting,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        if (isConnecting) "Conectando..."
                        else "Conectar"
                    )
                }

                if (feedback.isNotBlank()) {
                    Spacer(modifier = Modifier.height(12.dp))

                    Text(
                        text = feedback,
                        color = Color(0xFFE57373)
                    )
                }

            } else {

                Spacer(modifier = Modifier.height(12.dp))

                Text(
                    text = if (connectionError) {
                        "Conexão perdida. Tentando reconectar..."
                    } else {
                        "Conexão estabelecida"
                    },
                    color = if (connectionError) {
                        Color(0xFFE6B85C)
                    } else {
                        Color(0xFF81C784)
                    },
                    fontSize = 14.sp,
                    fontWeight = FontWeight.Medium
                )

                Spacer(modifier = Modifier.height(20.dp))

                Text(
                    text = "Informe sua música aqui",
                    fontSize = 25.sp,
                    fontWeight = FontWeight.Bold,
                    color = Color(0xFFD0D0D0)
                )

                Spacer(modifier = Modifier.height(22.dp))

                OutlinedTextField(
                    value = music,
                    onValueChange = { music = it },
                    label = { Text("Música ou trecho") },
                    placeholder = {
                        Text("Digite o título ou um trecho da letra")
                    },
                    modifier = Modifier.fillMaxWidth(),
                    minLines = 2,
                    maxLines = 4
                )

                Spacer(modifier = Modifier.height(10.dp))

                Row(
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Checkbox(
                        checked = isMedley,
                        onCheckedChange = {
                            isMedley = it

                            if (!it) {
                                secondMusic = ""
                            }
                        },
                        colors = CheckboxDefaults.colors(
                            checkedColor = Color(0xFFD0D0D0),
                            checkmarkColor = Color.Black
                        )
                    )

                    Text(
                        text = "É um medley?",
                        color = Color.White,
                        fontSize = 14.sp
                    )
                }

                if (isMedley) {

                    Spacer(modifier = Modifier.height(8.dp))

                    OutlinedTextField(
                        value = secondMusic,
                        onValueChange = { secondMusic = it },
                        label = { Text("Música ou trecho") },
                        placeholder = {
                            Text("Digite o segundo título ou trecho")
                        },
                        modifier = Modifier.fillMaxWidth(),
                        minLines = 2,
                        maxLines = 4
                    )
                }

                Spacer(modifier = Modifier.height(20.dp))

                OutlinedTextField(
                    value = author,
                    onValueChange = { author = it },
                    label = { Text("Autor") },
                    enabled = !unknownAuthor,
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )

                Row(
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Checkbox(
                        checked = unknownAuthor,
                        onCheckedChange = {
                            unknownAuthor = it

                            if (it) {
                                author = ""
                            }
                        },
                        colors = CheckboxDefaults.colors(
                            checkedColor = Color(0xFFD0D0D0),
                            checkmarkColor = Color.Black
                        )
                    )

                    Text(
                        text = "Não sei informar",
                        color = Color.White,
                        fontSize = 14.sp
                    )
                }

                Spacer(modifier = Modifier.height(22.dp))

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
                            feedback =
                                "Informe o autor ou marque 'Não sei informar'."
                            return@Button
                        }

                        scope.launch {

                            isSending = true
                            feedback = ""

                            try {
                                // Confirma que ainda existe um culto aberto.
                                val activeResponse = getJson(
                                    "${normalizedAddress()}/services/active"
                                )

                                val currentServiceId =
                                    if (activeResponse.optBoolean("active")) {
                                        activeResponse
                                            .getJSONObject("service")
                                            .getInt("id")
                                    } else {
                                        null
                                    }

                                if (currentServiceId == null) {
                                    serviceId = null
                                    feedback = "Não há culto aberto no momento."
                                    return@launch
                                }

                                serviceId = currentServiceId

                                val body = JSONObject().apply {
                                    put("service_id", currentServiceId)
                                    put("title", music.trim())

                                    put(
                                        "singer",
                                        if (unknownAuthor) "" else author.trim()
                                    )

                                    put("is_medley", isMedley)

                                    put(
                                        "second_title",
                                        if (isMedley) {
                                            secondMusic.trim()
                                        } else {
                                            JSONObject.NULL
                                        }
                                    )
                                }

                                postJson(
                                    "${normalizedAddress()}/songs",
                                    body
                                )

                                author = ""
                                music = ""
                                secondMusic = ""
                                isMedley = false
                                unknownAuthor = false

                                feedback = "Enviado com sucesso!"

                            } catch (e: Exception) {

                                feedback = when {
                                    e.message?.contains("HTTP 409") == true ->
                                        "Este culto já foi encerrado. Aguarde a abertura de outro."

                                    e.message?.contains("HTTP 422") == true ->
                                        "Os dados enviados são inválidos. Confira os campos."

                                    else ->
                                        "Falha na conexão ou no envio. Verifique a conexão e tente novamente."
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
                    enabled = !isSending && !connectionError,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        if (isSending) "Enviando..."
                        else "Enviar"
                    )
                }

                if (connectionError) {

                    Spacer(modifier = Modifier.height(12.dp))

                    Button(
                        onClick = {
                            scope.launch {
                                isConnecting = true

                                try {
                                    getJson("${normalizedAddress()}/")

                                    val success = refreshActiveService()

                                    if (success) {
                                        connectionError = false
                                        feedback = ""
                                    } else {
                                        feedback =
                                            "Servidor disponível, mas não foi possível consultar o culto."
                                    }

                                } catch (_: Exception) {
                                    feedback =
                                        "Ainda não foi possível estabelecer conexão."
                                } finally {
                                    isConnecting = false
                                }
                            }
                        },
                        enabled = !isConnecting,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            if (isConnecting) "Verificando..."
                            else "Tentar novamente"
                        )
                    }
                }

                if (feedback.isNotBlank()) {

                    Spacer(modifier = Modifier.height(14.dp))

                    Text(
                        text = feedback,
                        color = if (feedback == "Enviado com sucesso!") {
                            Color(0xFF81C784)
                        } else {
                            Color(0xFFE57373)
                        },
                        fontWeight = FontWeight.Medium
                    )
                }

                Spacer(modifier = Modifier.height(18.dp))

                TextButton(
                    onClick = {
                        isConnected = false
                        connectionError = false
                        serviceId = null
                        feedback = ""
                    },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Desconectar")
                }
            }
        }
    }
}

private suspend fun getJson(address: String): JSONObject {
    return withContext(Dispatchers.IO) {

        val connection =
            URL(address).openConnection() as HttpURLConnection

        try {
            connection.requestMethod = "GET"
            connection.connectTimeout = 5000
            connection.readTimeout = 5000

            val code = connection.responseCode

            if (code !in 200..299) {
                throw Exception("HTTP $code")
            }

            val response = connection.inputStream
                .bufferedReader()
                .use { it.readText() }

            JSONObject(response)

        } finally {
            connection.disconnect()
        }
    }
}

private suspend fun postJson(
    address: String,
    body: JSONObject
) {
    withContext(Dispatchers.IO) {

        val connection =
            URL(address).openConnection() as HttpURLConnection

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
                val error = connection.errorStream
                    ?.bufferedReader()
                    ?.use { it.readText() }

                throw Exception(
                    "HTTP $code: ${error ?: "Erro desconhecido"}"
                )
            }

        } finally {
            connection.disconnect()
        }
    }
}
