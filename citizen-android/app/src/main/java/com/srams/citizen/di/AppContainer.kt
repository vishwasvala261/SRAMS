package com.srams.citizen.di

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.srams.citizen.BuildConfig
import com.srams.citizen.data.api.LocationApi
import com.srams.citizen.data.repo.LocationRepository
import com.srams.citizen.ui.screens.department.DepartmentViewModel
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

/**
 * Manual dependency container (no Hilt, per AGENTS.md Section 6).
 */
object AppContainer {
    private val json: Json = Json {
        ignoreUnknownKeys = true
    }

    private val okHttpClient: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(10, TimeUnit.SECONDS)
        .build()

    private val retrofit: Retrofit = Retrofit.Builder()
        .baseUrl(BuildConfig.API_BASE_URL)
        .client(okHttpClient)
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()

    private val locationApi: LocationApi by lazy {
        retrofit.create(LocationApi::class.java)
    }

    val locationRepository: LocationRepository by lazy {
        LocationRepository(api = locationApi, json = json)
    }

    val departmentViewModelFactory: ViewModelProvider.Factory =
        object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T {
                return DepartmentViewModel(locationRepository) as T
            }
        }
}
