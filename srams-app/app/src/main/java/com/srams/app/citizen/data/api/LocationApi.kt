package com.srams.app.citizen.data.api

import retrofit2.http.GET
import retrofit2.http.Query

interface LocationApi {
    @GET("api/locations/states")
    suspend fun getStates(): LocationListResponseDto

    @GET("api/locations/districts")
    suspend fun getDistricts(
        @Query("state_id") stateId: String
    ): LocationListResponseDto

    @GET("api/locations/body-types")
    suspend fun getBodyTypes(): LocationListResponseDto

    @GET("api/locations/bodies")
    suspend fun getGoverningBodies(
        @Query("district_id") districtId: String,
        @Query("type") bodyType: String,
        @Query("state_id") stateId: String? = null
    ): LocationListResponseDto
}
