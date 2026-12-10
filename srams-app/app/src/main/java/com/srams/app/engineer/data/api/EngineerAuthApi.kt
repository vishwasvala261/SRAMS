package com.srams.app.engineer.data.api

import com.srams.app.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import okhttp3.Cookie
import okhttp3.CookieJar
import okhttp3.HttpUrl
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Response
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.http.Body
import retrofit2.http.POST
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit

@Serializable
data class EngineerLoginRequest(
    @SerialName("department_id") val departmentId: String,
    @SerialName("engineer_id") val engineerId: String,
    val password: String
)

@Serializable
data class EngineerProfileDto(
    @SerialName("engineer_id") val engineerId: String = "",
    @SerialName("full_name") val fullName: String = "",
    val designation: String = "",
    @SerialName("department_id") val departmentId: String = "",
    @SerialName("department_name") val departmentName: String = "",
    val state: String = "",
    val district: String = "",
    @SerialName("date_of_birth") val dateOfBirth: String = "",
    @SerialName("mobile_number") val mobileNumber: String = "",
    val email: String = "",
    @SerialName("joining_date") val joiningDate: String = "",
    val qualification: String = ""
)

@Serializable
data class EngineerLoginResponse(
    val success: Boolean = false,
    val authenticated: Boolean = false,
    val message: String = "",
    @SerialName("csrf_token") val csrfToken: String = "",
    val engineer: EngineerProfileDto? = null
)

@Serializable
data class EngineerApiErrorDetail(
    val code: String = "",
    val message: String = "",
    val fields: Map<String, String> = emptyMap()
)

@Serializable
data class EngineerApiErrorResponse(
    val success: Boolean = false,
    val authenticated: Boolean = false,
    val error: EngineerApiErrorDetail? = null
)

interface EngineerAuthApi {
    @POST("api/engineer/auth/login")
    suspend fun login(@Body request: EngineerLoginRequest): EngineerLoginResponse

    @retrofit2.http.GET("api/engineer/details")
    suspend fun details(): EngineerLoginResponse
}

object EngineerSessionStore {
    @Volatile
    var csrfToken: String = ""
        private set

    @Volatile
    var engineer: EngineerProfileDto? = null
        private set

    fun update(token: String, profile: EngineerProfileDto?) {
        csrfToken = token
        engineer = profile
    }

    fun clear() {
        csrfToken = ""
        engineer = null
    }
}

private class InMemoryCookieJar : CookieJar {
    private val store = ConcurrentHashMap<String, List<Cookie>>()

    override fun saveFromResponse(url: HttpUrl, cookies: List<Cookie>) {
        store[url.host] = cookies
    }

    override fun loadForRequest(url: HttpUrl): List<Cookie> {
        val now = System.currentTimeMillis()
        return store[url.host].orEmpty().filter { it.expiresAt >= now }
    }
}

private class CsrfInterceptor : Interceptor {
    private val mutatingMethods = setOf("POST", "PUT", "PATCH", "DELETE")

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val token = EngineerSessionStore.csrfToken
        val request = if (original.method in mutatingMethods && token.isNotBlank()) {
            original.newBuilder().header("X-CSRF-Token", token).build()
        } else {
            original
        }
        return chain.proceed(request)
    }
}

sealed interface EngineerLoginResult {
    data object Success : EngineerLoginResult
    data class Failure(val message: String, val fields: Map<String, String> = emptyMap()) : EngineerLoginResult
}

object EngineerAuthClient {
    private val json = Json { ignoreUnknownKeys = true }

    private val okHttpClient = OkHttpClient.Builder()
        .cookieJar(InMemoryCookieJar())
        .addInterceptor(CsrfInterceptor())
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(15, TimeUnit.SECONDS)
        .build()

    private val retrofit: Retrofit = Retrofit.Builder()
        .baseUrl(BuildConfig.API_BASE_URL)
        .client(okHttpClient)
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()

    fun <T> createService(serviceClass: Class<T>): T = retrofit.create(serviceClass)

    private val api: EngineerAuthApi = createService(EngineerAuthApi::class.java)

    suspend fun login(departmentId: String, engineerId: String, password: String): EngineerLoginResult =
        withContext(Dispatchers.IO) {
            try {
                val res = api.login(
                    EngineerLoginRequest(
                        departmentId = departmentId.trim().uppercase(),
                        engineerId = engineerId.trim().uppercase(),
                        password = password
                    )
                )
                if (res.success && res.authenticated && res.engineer != null) {
                    EngineerSessionStore.update(res.csrfToken, res.engineer)
                    EngineerLoginResult.Success
                } else {
                    EngineerLoginResult.Failure("Unable to log in right now. Please try again.")
                }
            } catch (e: HttpException) {
                val raw = e.response()?.errorBody()?.string().orEmpty()
                val parsed = runCatching { json.decodeFromString<EngineerApiErrorResponse>(raw) }.getOrNull()
                val msg = parsed?.error?.message?.takeIf { it.isNotBlank() }
                    ?: "Invalid Department ID, Engineer ID, or Password."
                EngineerLoginResult.Failure(msg, parsed?.error?.fields.orEmpty())
            } catch (_: Exception) {
                EngineerLoginResult.Failure("Unable to log in right now. Please try again.")
            }
        }

    suspend fun fetchDetails(): EngineerDetailsResult = withContext(Dispatchers.IO) {
        try {
            val res = api.details()
            val eng = res.engineer
            if (res.success && res.authenticated && eng != null) {
                EngineerSessionStore.update(EngineerSessionStore.csrfToken, eng)
                EngineerDetailsResult.Success(eng)
            } else {
                EngineerDetailsResult.Failure("Unable to load your profile details right now. Please try again.")
            }
        } catch (e: HttpException) {
            if (e.code() == 401 || e.code() == 403) {
                EngineerSessionStore.clear()
                EngineerDetailsResult.Unauthorized
            } else {
                EngineerDetailsResult.Failure("Unable to load your profile details right now. Please try again.")
            }
        } catch (_: Exception) {
            EngineerDetailsResult.Failure("Unable to load your profile details right now. Please try again.")
        }
    }
}

sealed interface EngineerDetailsResult {
    data class Success(val profile: EngineerProfileDto) : EngineerDetailsResult
    data object Unauthorized : EngineerDetailsResult
    data class Failure(val message: String) : EngineerDetailsResult
}
