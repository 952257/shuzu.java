import { readonly, ref } from "vue";

/**
 * 应用休眠监测：
 * - 切到其他应用（window blur / 失去焦点）
 * - 切到其他标签 / 最小化（Page Visibility）
 * - 页面冻结（Page Lifecycle freeze）
 */
const sleeping = ref(false);
const listeners = new Set();
let inited = false;

const shouldSleep = () => {
  if (typeof document === "undefined") return true;
  if (document.hidden) return true;
  if (document.visibilityState && document.visibilityState !== "visible") return true;
  try {
    if (!document.hasFocus()) return true;
  } catch {
    /* ignore */
  }
  return false;
};

const emit = (next) => {
  if (sleeping.value === next) return;
  sleeping.value = next;
  document.documentElement.classList.toggle("app-sleeping", next);
  document.documentElement.dataset.appSleep = next ? "1" : "0";
  listeners.forEach((fn) => {
    try {
      fn(next);
    } catch {
      /* ignore listener errors */
    }
  });
};

export const syncAppSleep = () => {
  emit(shouldSleep());
};

export const forceAppSleep = (next) => emit(!!next);

export const isAppSleeping = () => sleeping.value;

export const onAppSleepChange = (fn) => {
  listeners.add(fn);
  return () => listeners.delete(fn);
};

export const useAppSleep = () => ({
  sleeping: readonly(sleeping),
});

export const initAppSleep = () => {
  if (inited || typeof window === "undefined") {
    return () => {};
  }
  inited = true;

  const onBlur = () => emit(true);
  const onFocus = () => syncAppSleep();
  const onVisibility = () => syncAppSleep();
  const onFreeze = () => emit(true);
  const onResume = () => syncAppSleep();

  window.addEventListener("blur", onBlur);
  window.addEventListener("focus", onFocus);
  document.addEventListener("visibilitychange", onVisibility);
  document.addEventListener("freeze", onFreeze);
  document.addEventListener("resume", onResume);
  window.addEventListener("pagehide", onFreeze);
  window.addEventListener("pageshow", onResume);
  syncAppSleep();

  return () => {
    window.removeEventListener("blur", onBlur);
    window.removeEventListener("focus", onFocus);
    document.removeEventListener("visibilitychange", onVisibility);
    document.removeEventListener("freeze", onFreeze);
    document.removeEventListener("resume", onResume);
    window.removeEventListener("pagehide", onFreeze);
    window.removeEventListener("pageshow", onResume);
    document.documentElement.classList.remove("app-sleeping");
    delete document.documentElement.dataset.appSleep;
    inited = false;
  };
};
