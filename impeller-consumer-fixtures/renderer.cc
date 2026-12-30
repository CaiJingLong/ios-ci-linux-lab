// CPU metadata-only public Renderer/Core API calls; not a GPU render test.
#include "impeller/renderer/capabilities.h"
#include "impeller/core/texture_descriptor.h"
extern "C" __attribute__((visibility("default"))) int impeller_renderer_metadata_probe(int size,bool compute) {
  impeller::CapabilitiesBuilder builder;
  auto capabilities=builder.SetSupportsCompute(compute)
      .SetDefaultColorFormat(impeller::PixelFormat::kR8G8B8A8UNormInt).Build();
  impeller::TextureDescriptor desc;
  desc.storage_mode=impeller::StorageMode::kDevicePrivate;
  desc.format=capabilities->GetDefaultColorFormat();
  desc.size=impeller::ISize{size,size};
  const auto status=desc.Validate();
  return status.ok() && capabilities->SupportsCompute()==compute;
}
