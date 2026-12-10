package com.srams.citizen

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.srams.citizen.navigation.SramsNavGraph
import com.srams.shared.ui.theme.CitizenTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            CitizenTheme {
                SramsNavGraph()
            }
        }
    }
}
