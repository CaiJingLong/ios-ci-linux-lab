; Own Swiftcc ABI adapter. Binding actual Apple-local public pointer load proof run53263407996.
target triple = "arm64-apple-ios15.0"
@"$sSbN" = external global i8
declare swiftcc ptr @lab_translation_prepare_binding(ptr, ptr, ptr, ptr, ptr)
declare swiftcc ptr @lab_translation_make_host(i64, ptr, i1, i64, ptr, i1, double, double, double, double)
declare void @swift_release(ptr)
define swiftcc i64 @lab_translation_prepare_binding_source(ptr %gf, ptr %gc, ptr %sf, ptr %sc, ptr %out, ptr %valueType) {
entry:
  %bool = icmp eq ptr %valueType, @"$sSbN"
  br i1 %bool, label %ok, label %bad
ok:
  %result = call swiftcc ptr @lab_translation_prepare_binding(ptr %gf, ptr %gc, ptr %sf, ptr %sc, ptr %out)
  %bits = ptrtoint ptr %result to i64
  ret i64 %bits
bad:
  call void @swift_release(ptr %gc)
  call void @swift_release(ptr %sc)
  store ptr null, ptr %out, align 8
  ret i64 0
}
define swiftcc i64 @lab_translation_make_host_source(ptr %value, i64 %t0, ptr %t1, i1 %hasRect, double %x, double %y, double %width, double %height) {
entry:
  %w0 = load i64, ptr %value, align 8
  %a1 = getelementptr i8, ptr %value, i64 8
  %w1 = load ptr, ptr %a1, align 8
  %a2 = getelementptr i8, ptr %value, i64 16
  %w2 = load i1, ptr %a2, align 8
  %result = call swiftcc ptr @lab_translation_make_host(i64 %w0, ptr %w1, i1 %w2, i64 %t0, ptr %t1, i1 %hasRect, double %x, double %y, double %width, double %height)
  %bits = ptrtoint ptr %result to i64
  ret i64 %bits
}
