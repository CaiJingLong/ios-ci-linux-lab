target triple = "aarch64-unknown-linux-gnu"
@"$s15LabOpaquePublic8makeSeedyQrs6UInt64VFQOMQ" = external constant i8
@"$s15LabOpaquePublic8decorate_9transformQrx_s6UInt64VAEctAA4NodeRzlFQOMQ" = external constant i8
@"$s15LabOpaquePublic7HostingCMn" = external constant i8
declare swiftcc {ptr,i64} @swift_getOpaqueTypeMetadata2(i64,ptr,ptr,i64)
declare swiftcc ptr @swift_getOpaqueTypeConformance2(ptr,ptr,i64)
declare swiftcc {ptr,i64} @swift_getGenericMetadata(i64,ptr,ptr)
declare void @swift_release(ptr)
declare ptr @lab_allocate(ptr)
declare void @free(ptr)
declare i64 @lab_callback(i64)
declare i32 @lab_verify(i64,i64)
declare void @llvm.trap()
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
  call swiftcc void %destroy(ptr %value, ptr %metadata)
  ret void
}
define void @checkComplete(i64 %state) {
  %ok = icmp eq i64 %state, 0
  br i1 %ok, label %good, label %bad
bad:
  call void @llvm.trap()
  unreachable
good:
  ret void
}
define i32 @main() {
  %m0 = call swiftcc {ptr,i64} @swift_getOpaqueTypeMetadata2(i64 0, ptr null, ptr @"$s15LabOpaquePublic8makeSeedyQrs6UInt64VFQOMQ", i64 0)
  %seedMeta = extractvalue {ptr,i64} %m0, 0
  %state0 = extractvalue {ptr,i64} %m0, 1
  call void @checkComplete(i64 %state0)
  %seedWitness = call swiftcc ptr @swift_getOpaqueTypeConformance2(ptr null, ptr @"$s15LabOpaquePublic8makeSeedyQrs6UInt64VFQOMQ", i64 0)
  %seedBuf = call ptr @lab_allocate(ptr %seedMeta)
  call swiftcc void @"$s15LabOpaquePublic8makeSeedyQrs6UInt64VF"(ptr sret(i8) %seedBuf, i64 41)
  %args1 = alloca [2 x ptr], align 8
  %args1b = getelementptr ptr, ptr %args1, i64 1
  store ptr %seedMeta, ptr %args1, align 8
  store ptr %seedWitness, ptr %args1b, align 8
  %m1 = call swiftcc {ptr,i64} @swift_getOpaqueTypeMetadata2(i64 0, ptr %args1, ptr @"$s15LabOpaquePublic8decorate_9transformQrx_s6UInt64VAEctAA4NodeRzlFQOMQ", i64 0)
  %layerMeta = extractvalue {ptr,i64} %m1, 0
  %state1 = extractvalue {ptr,i64} %m1, 1
  call void @checkComplete(i64 %state1)
  %layerWitness = call swiftcc ptr @swift_getOpaqueTypeConformance2(ptr %args1, ptr @"$s15LabOpaquePublic8decorate_9transformQrx_s6UInt64VAEctAA4NodeRzlFQOMQ", i64 0)
  %layerBuf = call ptr @lab_allocate(ptr %layerMeta)
  call swiftcc void @"$s15LabOpaquePublic8decorate_9transformQrx_s6UInt64VAEctAA4NodeRzlF"(ptr sret(i8) %layerBuf, ptr %seedBuf, ptr @lab_transform, ptr null, ptr %seedMeta, ptr %seedWitness)
  call void @destroyValue(ptr %seedMeta, ptr %seedBuf)
  call void @free(ptr %seedBuf)
  %args2 = alloca [2 x ptr], align 8
  %args2b = getelementptr ptr, ptr %args2, i64 1
  store ptr %layerMeta, ptr %args2, align 8
  store ptr %layerWitness, ptr %args2b, align 8
  %hm = call swiftcc {ptr,i64} @swift_getGenericMetadata(i64 0, ptr %args2, ptr @"$s15LabOpaquePublic7HostingCMn")
  %hostMeta = extractvalue {ptr,i64} %hm, 0
  %state2 = extractvalue {ptr,i64} %hm, 1
  call void @checkComplete(i64 %state2)
  %host = call swiftcc ptr @"$s15LabOpaquePublic7HostingC4rootACyxGx_tcfC"(ptr %layerBuf, ptr swiftself %hostMeta)
  call void @free(ptr %layerBuf)
  %answer = call swiftcc i64 @"$s15LabOpaquePublic7HostingC4reads6UInt64VyF"(ptr swiftself %host)
  call void @swift_release(ptr %host)
  %life = call swiftcc i64 @"$s15LabOpaquePublic15lifecycleCountss6UInt64VyF"()
  %r = call i32 @lab_verify(i64 %answer,i64 %life)
  ret i32 %r
}
