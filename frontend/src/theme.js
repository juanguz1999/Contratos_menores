import { definePreset } from '@primeuix/themes';
import Aura from '@primeuix/themes/aura';

export const theme = definePreset(Aura, {
  semantic: {
    primary: {
      50: '#e9f6f3', 100: '#caeae3', 200: '#9ed8cc', 300: '#69c2b3',
      400: '#30a999', 500: '#078675', 600: '#067a6b', 700: '#06695f',
      800: '#07554e', 900: '#0a4541', 950: '#082e2d'
    },
    colorScheme: {
      light: { primary: { color: '#067a6b', contrastColor: '#ffffff', hoverColor: '#06695f', activeColor: '#07554e' } },
      dark: { primary: { color: '#69c2b3', contrastColor: '#082e2d', hoverColor: '#9ed8cc', activeColor: '#caeae3' } }
    }
  }
});

export const primeVueOptions = { theme: { preset: theme, options: { darkModeSelector: '[data-effective-theme="dark"]' } } };
