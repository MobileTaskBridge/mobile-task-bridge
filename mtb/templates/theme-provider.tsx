import { ThemeProvider } from './os/ThemeContext';
import { ThemeService } from './os/ThemeService';
import { LAUNCHER_STORAGE_KEY } from './os/launcher/types';

// The Theme Store has a shared service, not a per-app data store. Avoid
// loadLauncherLayout() here: even a read through that API persists a layout.
Object.defineProperty(window, '__mtbTheme', {
  get() {
    const manifest = ThemeService.getManifest();
    if (!manifest || !ThemeService.isReady()) return null;
    const stored = localStorage.getItem(LAUNCHER_STORAGE_KEY);
    const wallpaper = stored ? JSON.parse(stored)?.wallpaper : null;
    return {
      themes: manifest.themes.map(({id, title}) => ({id, title})),
      fontCount: manifest.fonts?.length ?? 0,
      aodCount: manifest.aod?.length ?? 0,
      currentTheme: ThemeService.getCurrentThemeId(),
      icons: ThemeService.getActiveComponentThemeId('icons'),
      statusbar: ThemeService.getActiveComponentThemeId('statusbar'),
      shade: ThemeService.getActiveComponentThemeId('shade'),
      wallpaper: wallpaper?.imageUrl ?? null
    };
  }
});
