target triple = "aarch64-unknown-linux-gnu"
@"$s15LabOpaquePublic8makeSeedyQrs6UInt64VFQOMQ" = external constant i8
@"$s15LabOpaquePublic8decorate_9transformQrx_s6UInt64VAEctAA4NodeRzlFQOMQ" = external constant i8
@"$s15LabOpaquePublic7HostingCMn" = external constant i8
@"$s15LabOpaquePublic4NodeMp" = external constant i8
@lab_got_seed = private global ptr @"$s15LabOpaquePublic8makeSeedyQrs6UInt64VFQOMQ"
@lab_got_layer = private global ptr @"$s15LabOpaquePublic8decorate_9transformQrx_s6UInt64VAEctAA4NodeRzlFQOMQ"
@lab_got_host = private global ptr @"$s15LabOpaquePublic7HostingCMn"
declare swiftcc ptr @swift_getTypeByMangledNameInContext2(ptr,i64,ptr,ptr)
declare swiftcc ptr @swift_getOpaqueTypeConformance2(ptr,ptr,i64)
declare ptr @swift_conformsToProtocol(ptr,ptr)
declare swiftcc {ptr,i64} @swift_getGenericMetadata(i64,ptr,ptr)
declare void @swift_release(ptr)
declare ptr @lab_allocate(ptr)
declare void @free(ptr)
declare i64 @lab_callback(i64)
declare i32 @lab_verify(i64,i64)
declare void @lab_check_witness(ptr,ptr,ptr,ptr,ptr,i64)
@lab_type_seed = private constant <{ i8, i32, [4 x i8], i8 }> <{ i8 2, i32 trunc (i64 sub (i64 ptrtoint (ptr @lab_got_seed to i64), i64 ptrtoint (ptr getelementptr inbounds (<{ i8, i32, [4 x i8], i8 }>, ptr @lab_type_seed, i32 0, i32 1) to i64)) to i32), [4 x i8] c"yQo_", i8 0 }>, section "swift5_typeref", align 2
@lab_type_layer = private constant <{ i8, i32, [1 x i8], i8, i32, [7 x i8], i8 }> <{ i8 2, i32 trunc (i64 sub (i64 ptrtoint (ptr @lab_got_layer to i64), i64 ptrtoint (ptr getelementptr inbounds (<{ i8, i32, [1 x i8], i8, i32, [7 x i8], i8 }>, ptr @lab_type_layer, i32 0, i32 1) to i64)) to i32), [1 x i8] c"y", i8 2, i32 trunc (i64 sub (i64 ptrtoint (ptr @lab_got_seed to i64), i64 ptrtoint (ptr getelementptr inbounds (<{ i8, i32, [1 x i8], i8, i32, [7 x i8], i8 }>, ptr @lab_type_layer, i32 0, i32 4) to i64)) to i32), [7 x i8] c"yQo_Qo_", i8 0 }>, section "swift5_typeref", align 2
@lab_type_host = private constant <{ i8, i32, [1 x i8], i8, i32, [1 x i8], i8, i32, [8 x i8], i8 }> <{ i8 2, i32 trunc (i64 sub (i64 ptrtoint (ptr @lab_got_host to i64), i64 ptrtoint (ptr getelementptr inbounds (<{ i8, i32, [1 x i8], i8, i32, [1 x i8], i8, i32, [8 x i8], i8 }>, ptr @lab_type_host, i32 0, i32 1) to i64)) to i32), [1 x i8] c"y", i8 2, i32 trunc (i64 sub (i64 ptrtoint (ptr @lab_got_layer to i64), i64 ptrtoint (ptr getelementptr inbounds (<{ i8, i32, [1 x i8], i8, i32, [1 x i8], i8, i32, [8 x i8], i8 }>, ptr @lab_type_host, i32 0, i32 4) to i64)) to i32), [1 x i8] c"y", i8 2, i32 trunc (i64 sub (i64 ptrtoint (ptr @lab_got_seed to i64), i64 ptrtoint (ptr getelementptr inbounds (<{ i8, i32, [1 x i8], i8, i32, [1 x i8], i8, i32, [8 x i8], i8 }>, ptr @lab_type_host, i32 0, i32 7) to i64)) to i32), [8 x i8] c"yQo_Qo_G", i8 0 }>, section "swift5_typeref", align 2
declare swiftcc void @"$s15LabOpaquePublic8makeSeedyQrs6UInt64VF"(ptr sret(i8), i64)
declare swiftcc void @"$s15LabOpaquePublic8decorate_9transformQrx_s6UInt64VAEctAA4NodeRzlF"(ptr sret(i8), ptr, ptr, ptr, ptr, ptr)
declare swiftcc ptr @"$s15LabOpaquePublic7HostingC4rootACyxGx_tcfC"(ptr, ptr swiftself)
declare swiftcc i64 @"$s15LabOpaquePublic7HostingC4reads6UInt64VyF"(ptr swiftself)
declare swiftcc i64 @"$s15LabOpaquePublic15lifecycleCountss6UInt64VyF"()
define swiftcc i64 @lab_transform(i64 %v, ptr swiftself %ctx) {
  %r = call i64 @lab_callback(i64 %v)
  ret i64 %r
}
define void @destroyValue(ptr %metadata, ptr %value) {
  %before = getelementptr ptr, ptr %metadata, i64 -1
  %table = load ptr, ptr %before, align 8
  %slot = getelementptr ptr, ptr %table, i64 1
  %destroy = load ptr, ptr %slot, align 8
  call void %destroy(ptr %value, ptr %metadata)
  ret void
}
define void @copyValue(ptr %metadata, ptr %dest, ptr %src) {
  %before = getelementptr ptr, ptr %metadata, i64 -1
  %table = load ptr, ptr %before, align 8
  %slot = getelementptr ptr, ptr %table, i64 2
  %copy = load ptr, ptr %slot, align 8
  %result = call ptr %copy(ptr %dest, ptr %src, ptr %metadata)
  ret void
}
define i32 @main() {
  %seedMeta = call swiftcc ptr @swift_getTypeByMangledNameInContext2(ptr @lab_type_seed, i64 9, ptr null, ptr null)
  %layerMeta = call swiftcc ptr @swift_getTypeByMangledNameInContext2(ptr @lab_type_layer, i64 18, ptr null, ptr null)
  %hostMeta = call swiftcc ptr @swift_getTypeByMangledNameInContext2(ptr @lab_type_host, i64 25, ptr null, ptr null)
  %seedWitness = call swiftcc ptr @swift_getOpaqueTypeConformance2(ptr null, ptr @"$s15LabOpaquePublic8makeSeedyQrs6UInt64VFQOMQ", i64 1)
  %seedQuery = call ptr @swift_conformsToProtocol(ptr %seedMeta, ptr @"$s15LabOpaquePublic4NodeMp")
  %layerQuery = call ptr @swift_conformsToProtocol(ptr %layerMeta, ptr @"$s15LabOpaquePublic4NodeMp")
  %hostArgs = alloca [2 x ptr], align 8
  %hostArgs1 = getelementptr ptr, ptr %hostArgs, i64 1
  store ptr %layerMeta, ptr %hostArgs, align 8
  store ptr %layerQuery, ptr %hostArgs1, align 8
  %canonical = call swiftcc {ptr,i64} @swift_getGenericMetadata(i64 0, ptr %hostArgs, ptr @"$s15LabOpaquePublic7HostingCMn")
  %canonicalMeta = extractvalue {ptr,i64} %canonical, 0
  %canonicalState = extractvalue {ptr,i64} %canonical, 1
  call void @lab_check_witness(ptr %seedWitness, ptr %seedQuery, ptr %layerQuery, ptr %hostMeta, ptr %canonicalMeta, i64 %canonicalState)
  %seedBuf = call ptr @lab_allocate(ptr %seedMeta)
  %layerBuf = call ptr @lab_allocate(ptr %layerMeta)
  call swiftcc void @"$s15LabOpaquePublic8makeSeedyQrs6UInt64VF"(ptr sret(i8) %seedBuf, i64 41)
  call swiftcc void @"$s15LabOpaquePublic8decorate_9transformQrx_s6UInt64VAEctAA4NodeRzlF"(ptr sret(i8) %layerBuf, ptr %seedBuf, ptr @lab_transform, ptr null, ptr %seedMeta, ptr %seedQuery)
  %hostBuf = call ptr @lab_allocate(ptr %layerMeta)
  call void @copyValue(ptr %layerMeta, ptr %hostBuf, ptr %layerBuf)
  %host = call swiftcc ptr @"$s15LabOpaquePublic7HostingC4rootACyxGx_tcfC"(ptr %hostBuf, ptr swiftself %hostMeta)
  call void @free(ptr %hostBuf)
  %answer = call swiftcc i64 @"$s15LabOpaquePublic7HostingC4reads6UInt64VyF"(ptr swiftself %host)
  call void @swift_release(ptr %host)
  call void @destroyValue(ptr %layerMeta, ptr %layerBuf)
  call void @free(ptr %layerBuf)
  call void @destroyValue(ptr %seedMeta, ptr %seedBuf)
  call void @free(ptr %seedBuf)
  %life = call swiftcc i64 @"$s15LabOpaquePublic15lifecycleCountss6UInt64VyF"()
  %r = call i32 @lab_verify(i64 %answer,i64 %life)
  ret i32 %r
}
