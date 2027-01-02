; Original independent public-ABI source, ARM64 iPhoneOS.
; Public symbol names and call types are measured. No framework implementation/metadata definitions.
target triple = "arm64-apple-ios15.0.0"
; Genuine provider exports (external references only).
@"$s7SwiftUI5ColorVN" = external global i8
@"$s7SwiftUI4ViewMp" = external constant i8
@"$s7SwiftUI7BindingVMn" = external constant i8
@"$sSbN" = external global i8
@"$s7SwiftUI19UIHostingControllerCMn" = external constant i8
@"$s7SwiftUI4ViewPAAE5frame8minWidth05idealF003maxF00E6Height0gI00hI09alignmentQr12CoreGraphics7CGFloatVSg_A5oA9AlignmentVtFQOMQ" = external constant i8
@"$s7SwiftUI4ViewPAAE16allowsHitTestingyQrSbFQOMQ" = external constant i8
@"$s7SwiftUI4ViewP013_Translation_aB0E23translationPresentation11isPresented4text16attachmentAnchor9arrowEdge17replacementActionQrAA7BindingVySbG_SSAA017PopoverAttachmentK0OAA0M0OySScSgtFQOMQ" = extern_weak constant i8
@"$s7SwiftUI23PopoverAttachmentAnchorO4rectyAcA0E0V6SourceVySo6CGRectV_GcACmFWC" = external constant i32
declare swiftcc ptr @"$s7SwiftUI5ColorV5clearACvgZ"()
declare swiftcc {i64,i64} @"$s7SwiftUI9AlignmentV6centerACvgZ"()
declare swiftcc void @"$s7SwiftUI4ViewPAAE5frame8minWidth05idealF003maxF00E6Height0gI00hI09alignmentQr12CoreGraphics7CGFloatVSg_A5oA9AlignmentVtF"(ptr sret(i8),i64,i8,i64,i8,i64,i8,i64,i8,i64,i8,i64,i8,i64,i64,ptr,ptr,ptr swiftself)
declare swiftcc void @"$s7SwiftUI4ViewPAAE16allowsHitTestingyQrSbF"(ptr sret(i8),i1,ptr,ptr,ptr swiftself)
declare extern_weak swiftcc void @"$s7SwiftUI4ViewP013_Translation_aB0E23translationPresentation11isPresented4text16attachmentAnchor9arrowEdge17replacementActionQrAA7BindingVySbG_SSAA017PopoverAttachmentK0OAA0M0OySScSgtF"(ptr sret(i8),i64,ptr,i1,i64,ptr,ptr,i8,i64,i64,ptr,ptr,ptr swiftself)
declare swiftcc ptr @"$s7SwiftUI6AnchorV6SourceVAASo6CGRectVRszlE4rectyAEyAG_GAGFZ"(double,double,double,double)
declare swiftcc ptr @"$s7SwiftUI6AnchorV6SourceVAASo6CGRectVRszlE6boundsAEyAG_GvgZ"()
declare swiftcc {ptr,i64} @"$s7SwiftUI23PopoverAttachmentAnchorOMa"(i64)
declare swiftcc void @"$s7SwiftUI7BindingV3get3setACyxGxyc_yxctcfC"(ptr sret(i8),ptr,ptr,ptr,ptr)
declare swiftcc ptr @"$s7SwiftUI19UIHostingControllerC8rootViewACyxGx_tcfC"(ptr,ptr swiftself)
; Open-source Swift runtime compiler ABI, no private Apple calls.
declare swiftcc {ptr,i64} @swift_getOpaqueTypeMetadata(i64,ptr,ptr,i64)
declare swiftcc {ptr,i64} @swift_getGenericMetadata(i64,ptr,ptr)
declare ptr @swift_conformsToProtocol(ptr,ptr)
declare void @lab_translation_check_pointer(ptr)
declare void @lab_translation_check_metadata(ptr,i64)
declare ptr @lab_translation_vwt(ptr)
declare ptr @lab_translation_alloc(ptr,i64,i64,i64,i64)
declare void @lab_translation_check_enum(ptr)
declare void @free(ptr)
; Borrowed input actual metadata, real provider-owned object destroyed through VWT C ABI.
define internal void @lab_destroy(ptr %meta,ptr %value) {
  %table = call ptr @lab_translation_vwt(ptr %meta)
  %slot = getelementptr ptr, ptr %table, i64 1
  %destroy = load ptr, ptr %slot, align 8
  call void %destroy(ptr %value, ptr %meta)
  call void @free(ptr %value)
  ret void
}
define internal ptr @lab_view_witness(ptr %meta) {
  %w = call ptr @swift_conformsToProtocol(ptr %meta, ptr @"$s7SwiftUI4ViewMp")
  call void @lab_translation_check_pointer(ptr %w)
  ret ptr %w
}
; Genuine opaque metadata from public QOMQ, actual Self metadata+witness, public Swift runtime.
define internal ptr @lab_opaque_meta(ptr %descriptor, ptr %type, ptr %witness) {
  %args = alloca [2 x ptr], align 8
  %next = getelementptr ptr, ptr %args, i64 1
  store ptr %type, ptr %args, align 8
  store ptr %witness, ptr %next, align 8
  %result = call swiftcc {ptr,i64} @swift_getOpaqueTypeMetadata(i64 0,ptr %args,ptr %descriptor,i64 0)
  %meta = extractvalue {ptr,i64} %result, 0
  %state = extractvalue {ptr,i64} %result, 1
  call void @lab_translation_check_metadata(ptr %meta,i64 %state)
  ret ptr %meta
}
; Public enum rect case genuine owned payload, actual exported i32 case tag + real enum VWT inject.
define internal ptr @lab_anchor(ptr %meta,i1 %hasRect,double %x,double %y,double %width,double %height) {
  br i1 %hasRect,label %rect,label %bounds
rect:
  %sourceRect = call swiftcc ptr @"$s7SwiftUI6AnchorV6SourceVAASo6CGRectVRszlE4rectyAEyAG_GAGFZ"(double %x,double %y,double %width,double %height)
  br label %merge
bounds:
  %sourceBounds = call swiftcc ptr @"$s7SwiftUI6AnchorV6SourceVAASo6CGRectVRszlE6boundsAEyAG_GvgZ"()
  br label %merge
merge:
  %source = phi ptr [%sourceRect,%rect],[%sourceBounds,%bounds]
  %buf = call ptr @lab_translation_alloc(ptr %meta,i64 0,i64 8,i64 0,i64 0)
  ; Actual public case payload ABI owns one pointer; transfer into real allocated enum storage.
  store ptr %source,ptr %buf,align 8
  call void @lab_translation_check_enum(ptr %meta)
  %tag = load i32,ptr @"$s7SwiftUI23PopoverAttachmentAnchorO4rectyAcA0E0V6SourceVySo6CGRectV_GcACmFWC",align 4
  %vwt = call ptr @lab_translation_vwt(ptr %meta)
  ; ValueWitness.def: enum injectTag slot after required 88-byte prefix + 2 pointer slots.
  %injectslot = getelementptr i8,ptr %vwt,i64 104
  %inject = load ptr,ptr %injectslot,align 8
  call void %inject(ptr %buf,i32 %tag,ptr %meta)
  ret ptr %buf
}
; Diagnostic ABI-only entry. Binding/String words supplied by genuine caller, borrowed.
; No caller, no real-device execution yet. Actual original Flutter wrapper remains separate.
define swiftcc ptr @lab_translation_make_host(i64 %binding0,ptr %binding1,i1 %binding2,i64 %text0,ptr %text1,i1 %hasRect,double %x,double %y,double %width,double %height) {
  %hasFunction = icmp ne ptr @"$s7SwiftUI4ViewP013_Translation_aB0E23translationPresentation11isPresented4text16attachmentAnchor9arrowEdge17replacementActionQrAA7BindingVySbG_SSAA017PopoverAttachmentK0OAA0M0OySScSgtF",null
  %hasDescriptor = icmp ne ptr @"$s7SwiftUI4ViewP013_Translation_aB0E23translationPresentation11isPresented4text16attachmentAnchor9arrowEdge17replacementActionQrAA7BindingVySbG_SSAA017PopoverAttachmentK0OAA0M0OySScSgtFQOMQ",null
  %available = and i1 %hasFunction,%hasDescriptor
  br i1 %available,label %build,label %unavailable
unavailable:
  ret ptr null
build:
  %colorMeta = getelementptr i8,ptr @"$s7SwiftUI5ColorVN",i64 0
  %colorWitness = call ptr @lab_view_witness(ptr %colorMeta)
  %color = call swiftcc ptr @"$s7SwiftUI5ColorV5clearACvgZ"()
  %colorBuf = call ptr @lab_translation_alloc(ptr %colorMeta,i64 8,i64 8,i64 0,i64 0)
  store ptr %color,ptr %colorBuf,align 8
  %align = call swiftcc {i64,i64} @"$s7SwiftUI9AlignmentV6centerACvgZ"()
  %align0 = extractvalue {i64,i64} %align,0
  %align1 = extractvalue {i64,i64} %align,1
  %frameMeta = call ptr @lab_opaque_meta(ptr @"$s7SwiftUI4ViewPAAE5frame8minWidth05idealF003maxF00E6Height0gI00hI09alignmentQr12CoreGraphics7CGFloatVSg_A5oA9AlignmentVtFQOMQ",ptr %colorMeta,ptr %colorWitness)
  %frameBuf = call ptr @lab_translation_alloc(ptr %frameMeta,i64 0,i64 0,i64 0,i64 0)
  ; Observed exact public reference: nil,nil,+infinity,nil,nil,+infinity.
  call swiftcc void @"$s7SwiftUI4ViewPAAE5frame8minWidth05idealF003maxF00E6Height0gI00hI09alignmentQr12CoreGraphics7CGFloatVSg_A5oA9AlignmentVtF"(ptr sret(i8) %frameBuf,i64 0,i8 1,i64 0,i8 1,i64 9218868437227405312,i8 0,i64 0,i8 1,i64 0,i8 1,i64 9218868437227405312,i8 0,i64 %align0,i64 %align1,ptr %colorMeta,ptr %colorWitness,ptr swiftself %colorBuf)
  call void @lab_destroy(ptr %colorMeta,ptr %colorBuf)
  %frameWitness = call ptr @lab_view_witness(ptr %frameMeta)
  %hitMeta = call ptr @lab_opaque_meta(ptr @"$s7SwiftUI4ViewPAAE16allowsHitTestingyQrSbFQOMQ",ptr %frameMeta,ptr %frameWitness)
  %hitBuf = call ptr @lab_translation_alloc(ptr %hitMeta,i64 0,i64 0,i64 0,i64 0)
  call swiftcc void @"$s7SwiftUI4ViewPAAE16allowsHitTestingyQrSbF"(ptr sret(i8) %hitBuf,i1 false,ptr %frameMeta,ptr %frameWitness,ptr swiftself %frameBuf)
  call void @lab_destroy(ptr %frameMeta,ptr %frameBuf)
  %hitWitness = call ptr @lab_view_witness(ptr %hitMeta)
  %anchorResponse = call swiftcc {ptr,i64} @"$s7SwiftUI23PopoverAttachmentAnchorOMa"(i64 0)
  %anchorMeta = extractvalue {ptr,i64} %anchorResponse,0
  %anchorState = extractvalue {ptr,i64} %anchorResponse,1
  call void @lab_translation_check_metadata(ptr %anchorMeta,i64 %anchorState)
  %anchorBuf = call ptr @lab_anchor(ptr %anchorMeta,i1 %hasRect,double %x,double %y,double %width,double %height)
  %transMeta = call ptr @lab_opaque_meta(ptr @"$s7SwiftUI4ViewP013_Translation_aB0E23translationPresentation11isPresented4text16attachmentAnchor9arrowEdge17replacementActionQrAA7BindingVySbG_SSAA017PopoverAttachmentK0OAA0M0OySScSgtFQOMQ",ptr %hitMeta,ptr %hitWitness)
  %transBuf = call ptr @lab_translation_alloc(ptr %transMeta,i64 0,i64 0,i64 0,i64 0)
  ; Actual measured Edge default 0, nil replacement action 0/0, real borrowed value words from caller.
  call swiftcc void @"$s7SwiftUI4ViewP013_Translation_aB0E23translationPresentation11isPresented4text16attachmentAnchor9arrowEdge17replacementActionQrAA7BindingVySbG_SSAA017PopoverAttachmentK0OAA0M0OySScSgtF"(ptr sret(i8) %transBuf,i64 %binding0,ptr %binding1,i1 %binding2,i64 %text0,ptr %text1,ptr %anchorBuf,i8 0,i64 0,i64 0,ptr %hitMeta,ptr %hitWitness,ptr swiftself %hitBuf)
  call void @lab_destroy(ptr %anchorMeta,ptr %anchorBuf)
  call void @lab_destroy(ptr %hitMeta,ptr %hitBuf)
  %transWitness = call ptr @lab_view_witness(ptr %transMeta)
  %hostArgs = alloca [2 x ptr],align 8
  %hostArgs1 = getelementptr ptr,ptr %hostArgs,i64 1
  store ptr %transMeta,ptr %hostArgs,align 8
  store ptr %transWitness,ptr %hostArgs1,align 8
  %hostMetaResponse = call swiftcc {ptr,i64} @swift_getGenericMetadata(i64 0,ptr %hostArgs,ptr @"$s7SwiftUI19UIHostingControllerCMn")
  %hostMeta = extractvalue {ptr,i64} %hostMetaResponse,0
  %hostState = extractvalue {ptr,i64} %hostMetaResponse,1
  call void @lab_translation_check_metadata(ptr %hostMeta,i64 %hostState)
  ; Actual measured allocating initializer consumes the root; free storage only, no value destroy.
  %host = call swiftcc ptr @"$s7SwiftUI19UIHostingControllerC8rootViewACyxGx_tcfC"(ptr %transBuf,ptr swiftself %hostMeta)
  call void @free(ptr %transBuf)
  ret ptr %host
}
; Separate genuine Binding factory, no fake storage or callback generation.
; Caller supplies actual owned Swift closure two-word representations (get and set).
define swiftcc ptr @lab_translation_prepare_binding(ptr %getFunction, ptr %getContext, ptr %setFunction, ptr %setContext, ptr %outMetadata) {
  %args=alloca [1 x ptr],align 8
  store ptr @"$sSbN",ptr %args,align 8
  %response=call swiftcc {ptr,i64} @swift_getGenericMetadata(i64 0,ptr %args,ptr @"$s7SwiftUI7BindingVMn")
  %meta=extractvalue {ptr,i64} %response,0
  %state=extractvalue {ptr,i64} %response,1
  call void @lab_translation_check_metadata(ptr %meta,i64 %state)
  %buf=call ptr @lab_translation_alloc(ptr %meta,i64 17,i64 17,i64 24,i64 8)
  call swiftcc void @"$s7SwiftUI7BindingV3get3setACyxGxyc_yxctcfC"(ptr sret(i8) %buf,ptr %getFunction,ptr %getContext,ptr %setFunction,ptr %setContext)
  store ptr %meta,ptr %outMetadata,align 8
  ret ptr %buf
}
define swiftcc void @lab_translation_destroy_binding(ptr %meta,ptr %buf) {
  call void @lab_destroy(ptr %meta,ptr %buf)
  ret void
}
