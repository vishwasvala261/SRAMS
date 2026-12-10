package com.srams.app.citizen.data.api

import kotlinx.serialization.Serializable

@Serializable
data class LocationItemDto(
    val code: String = "",
    val name: String = "",
    val tier: String? = null
)

@Serializable
data class LocationListResponseDto(
    val items: List<LocationItemDto> = emptyList()
)

@Serializable
data class ApiErrorDto(
    val error: String? = null
)
