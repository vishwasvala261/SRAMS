package com.srams.app.citizen.data.repo

import com.srams.app.citizen.data.api.ApiErrorDto
import com.srams.app.citizen.data.api.LocationApi
import com.srams.app.citizen.data.api.LocationListResponseDto
import com.srams.app.citizen.util.AppResult
import kotlinx.serialization.json.Json
import retrofit2.HttpException
import java.io.IOException

data class LocationOption(
    val code: String,
    val name: String,
    val tier: String? = null
)

class LocationRepository(
    private val api: LocationApi,
    private val json: Json
) {
    suspend fun getStates(): AppResult<List<LocationOption>> =
        safeCall("Unable to load states. Please check your connection and try again.") {
            api.getStates()
        }

    suspend fun getDistricts(stateCode: String): AppResult<List<LocationOption>> =
        safeCall("Unable to load districts. Please try again.") {
            api.getDistricts(stateId = stateCode)
        }

    suspend fun getBodyTypes(): AppResult<List<LocationOption>> =
        safeCall("Unable to load governing body types. Please try again.") {
            api.getBodyTypes()
        }

    suspend fun getGoverningBodies(
        districtCode: String,
        bodyTypeCode: String,
        stateCode: String?
    ): AppResult<List<LocationOption>> =
        safeCall("Unable to load governing bodies. Please try again.") {
            api.getGoverningBodies(
                districtId = districtCode,
                bodyType = bodyTypeCode,
                stateId = stateCode?.takeIf { it.isNotBlank() }
            )
        }

    private suspend fun safeCall(
        fallbackMessage: String,
        block: suspend () -> LocationListResponseDto
    ): AppResult<List<LocationOption>> {
        return try {
            val normalized = block().items
                .map { item ->
                    LocationOption(
                        code = item.code.trim(),
                        name = item.name.trim(),
                        tier = item.tier?.trim()?.takeIf { it.isNotEmpty() }
                    )
                }
                .filter { it.code.isNotEmpty() && it.name.isNotEmpty() }
            AppResult.Success(normalized)
        } catch (e: HttpException) {
            val serverMessage = e.response()?.errorBody()?.string()?.let { body ->
                runCatching { json.decodeFromString<ApiErrorDto>(body).error }.getOrNull()
            }?.takeIf { it.isNotBlank() }
            AppResult.Error(serverMessage ?: fallbackMessage)
        } catch (_: IOException) {
            AppResult.Error("Cannot reach the server. Make sure the backend is running and try again.")
        } catch (_: Exception) {
            AppResult.Error(fallbackMessage)
        }
    }
}
