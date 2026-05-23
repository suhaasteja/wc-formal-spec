import Lake
open Lake DSL

package «wc-spec» where
  name := "wc-spec"
  version := "0.1.0"

lean_lib «WcCore» where
  roots := #[`WcCore]

lean_lib «WcEdgeCases» where
  roots := #[`WcEdgeCases]

lean_lib «WcFlags» where
  roots := #[`WcFlags]

lean_lib «WcSyscall» where
  roots := #[`WcSyscall]
