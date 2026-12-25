[app]
title = Deye Monitor
package.name = deyemonitor
package.domain = com.deye
source.dir = .
source.include_exts = py
version = 1.0

requirements = python3,kivy,pysolarmanv5,pyjnius,android

android.permissions = INTERNET, ACCESS_NETWORK_STATE, ACCESS_WIFI_STATE
android.api = 33
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a