package com.allinone.companion

import android.content.Intent
import android.os.Bundle
import android.widget.Button
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.google.zxing.integration.android.IntentIntegrator
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import java.io.OutputStream
import java.net.Socket
import android.os.Build

class MainActivity : AppCompatActivity() {

    private lateinit var statusText: TextView
    private lateinit var scanButton: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        statusText = findViewById(R.id.statusText)
        scanButton = findViewById(R.id.scanButton)

        scanButton.setOnClickListener {
            startQrScanner()
        }
        
        statusText.text = "Device: " + Build.MODEL
    }

    private fun startQrScanner() {
        val integrator = IntentIntegrator(this)
        integrator.setDesiredBarcodeFormats(IntentIntegrator.QR_CODE)
        integrator.setPrompt("Scan the QR code on your PC screen")
        integrator.setCameraId(0)
        integrator.setBeepEnabled(false)
        integrator.setBarcodeImageEnabled(false)
        integrator.initiateScan()
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        val result = IntentIntegrator.parseActivityResult(requestCode, resultCode, data)
        if (result != null) {
            if (result.contents == null) {
                Toast.makeText(this, "Cancelled", Toast.LENGTH_LONG).show()
            } else {
                connectToPc(result.contents)
            }
        } else {
            super.onActivityResult(requestCode, resultCode, data)
        }
    }

    private fun connectToPc(qrPayload: String) {
        // Expected: AIOM:IP:PORT:TOKEN
        val parts = qrPayload.split(":")
        if (parts.size != 4 || parts[0] != "AIOM") {
            statusText.text = "Invalid QR Code"
            return
        }

        val ip = parts[1]
        val port = parts[2].toInt()
        val token = parts[3]
        val deviceName = Build.MODEL

        statusText.text = "Connecting to $ip..."

        CoroutineScope(Dispatchers.IO).launch {
            try {
                val socket = Socket(ip, port)
                val outputStream: OutputStream = socket.getOutputStream()
                
                val message = "CONNECT:$token:$deviceName"
                outputStream.write(message.toByteArray(Charsets.UTF_8))
                
                // Keep socket open or handle response (simplified for now)
                runOnUiThread {
                    statusText.text = "Connected to PC!"
                    scanButton.isEnabled = false
                    scanButton.text = "Linked"
                }
                
                socket.close() 
            } catch (e: Exception) {
                runOnUiThread {
                    statusText.text = "Connection Failed: ${e.message}"
                }
            }
        }
    }
}
