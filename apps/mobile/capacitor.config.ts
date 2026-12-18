// Capacitor Android wrapper configuration (post-web stability)
const config = {
  appId: "ai.karma.field",
  appName: "KARMA Field",
  webDir: "../web/out",
  server: {
    androidScheme: "https",
  },
  plugins: {
    Camera: {
      permissions: ["camera", "photos"],
    },
  },
};

export default config;
