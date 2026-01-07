const env = process.env.REACT_APP_ENV || "development";

const config = {
  development: {
    apiUrl: process.env.REACT_APP_BACKEND_API_URL,
    supabaseUrl: process.env.REACT_APP_SUPABASE_URL,
    supabaseAnonKey: process.env.REACT_APP_SUPABASE_ANON_KEY,
  },
  production: {
    apiUrl: process.env.REACT_APP_BACKEND_API_URL,
    supabaseUrl: process.env.REACT_APP_SUPABASE_URL,
    supabaseAnonKey: process.env.REACT_APP_SUPABASE_ANON_KEY,
  },
};

export default config[env];
