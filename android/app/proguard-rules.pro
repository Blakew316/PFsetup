# kotlinx.serialization
-keepattributes *Annotation*, InnerClasses
-keepclassmembers class com.processorfreedom.pffireworks.** {
    *** Companion;
}
-keepclasseswithmembers class com.processorfreedom.pffireworks.** {
    kotlinx.serialization.KSerializer serializer(...);
}
