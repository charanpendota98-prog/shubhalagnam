"use client";

import { createContext, useContext, useEffect, useState, type ComponentProps, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import LocaleLink from "@/components/LocaleLink";
import { readVendorDiscovery } from "@/lib/vendor-discovery";

const DirectoryVisible = createContext(false);
export const useVendorDiscovery = () => useContext(DirectoryVisible);

export function VendorDiscoveryProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    let latest: AbortController | undefined;
    const refresh = async () => {
      latest?.abort();
      const controller = new AbortController();
      latest = controller;
      const timeout = setTimeout(() => controller.abort(), 1500);
      const published = await readVendorDiscovery("", controller.signal);
      clearTimeout(timeout);
      if (latest === controller) setVisible(published);
    };
    void refresh();
    window.addEventListener("focus", refresh);
    return () => {
      const pending = latest;
      latest = undefined;
      pending?.abort();
      window.removeEventListener("focus", refresh);
    };
  }, [pathname]);
  return <DirectoryVisible.Provider value={visible}>{children}</DirectoryVisible.Provider>;
}

/** Back links in vendor workflows must not promote an empty directory either. */
export function VendorDirectoryLink(props: ComponentProps<typeof LocaleLink>) {
  return useVendorDiscovery() ? <LocaleLink {...props} /> : null;
}
