import React, { useState, useEffect } from "react";
import "./App.css";
import { BrowserRouter, Routes, Route, NavLink, useLocation } from "react-router-dom";
import axios from "axios";
import {
  LayoutDashboard,
  Trophy,
  Gamepad2,
  Users,
  History,
  Settings,
  Menu,
  X,
  TrendingUp,
  Target,
  Zap,
  Award,
  Clock,
  ChevronRight,
  ToggleLeft,
  ToggleRight,
  Bot,
  RefreshCw
} from "lucide-react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar
} from "recharts";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// ==================== SIDEBAR ====================
const Sidebar = ({ isOpen, setIsOpen }) => {
  const location = useLocation();
  
  const navItems = [
    { path: "/", icon: LayoutDashboard, label: "Dashboard" },
    { path: "/leaderboard", icon: Trophy, label: "Лидеры" },
    { path: "/games", icon: Gamepad2, label: "Игры" },
    { path: "/users", icon: Users, label: "Игроки" },
    { path: "/history", icon: History, label: "История" },
    { path: "/settings", icon: Settings, label: "Настройки" },
  ];

  return (
    <>
      {/* Mobile overlay */}
      {isOpen && (
        <div 
          className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 md:hidden"
          onClick={() => setIsOpen(false)}
        />
      )}
      
      {/* Sidebar */}
      <aside className={`
        fixed md:sticky top-0 left-0 z-50 h-screen w-64
        bg-zinc-950 border-r border-zinc-800
        transform transition-transform duration-300 ease-in-out
        ${isOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'}
        flex flex-col
      `}>
        {/* Logo */}
        <div className="p-6 border-b border-zinc-800">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-gradient-to-br from-fuchsia-600 to-purple-600 flex items-center justify-center">
              <Bot className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white font-['Chakra_Petch']">
                GAME BOT
              </h1>
              <p className="text-xs text-zinc-500 uppercase tracking-widest">Admin Panel</p>
            </div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 p-4 space-y-1">
          {navItems.map((item) => {
            const isActive = location.pathname === item.path;
            return (
              <NavLink
                key={item.path}
                to={item.path}
                onClick={() => setIsOpen(false)}
                className={`
                  flex items-center gap-3 px-4 py-3 text-sm font-medium
                  transition-all duration-200
                  ${isActive 
                    ? 'bg-fuchsia-600/20 text-fuchsia-400 border-l-2 border-fuchsia-500' 
                    : 'text-zinc-400 hover:text-white hover:bg-white/5 border-l-2 border-transparent'
                  }
                `}
                data-testid={`nav-${item.label.toLowerCase()}`}
              >
                <item.icon className="w-5 h-5" strokeWidth={1.5} />
                <span>{item.label}</span>
                {isActive && <ChevronRight className="w-4 h-4 ml-auto" />}
              </NavLink>
            );
          })}
        </nav>

        {/* Bot Status */}
        <div className="p-4 border-t border-zinc-800">
          <div className="glass p-4">
            <div className="flex items-center gap-2 mb-2">
              <div className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse" />
              <span className="text-xs text-zinc-400 uppercase tracking-wider">Bot Online</span>
            </div>
            <p className="text-xs text-zinc-500">Telegram Bot активен</p>
          </div>
        </div>
      </aside>
    </>
  );
};

// ==================== STAT CARD ====================
const StatCard = ({ title, value, icon: Icon, trend, color = "fuchsia" }) => {
  const colors = {
    fuchsia: "from-fuchsia-600 to-purple-600",
    cyan: "from-cyan-500 to-blue-600",
    amber: "from-amber-500 to-orange-600",
    emerald: "from-emerald-500 to-teal-600"
  };

  return (
    <div className="relative overflow-hidden bg-zinc-900 border border-zinc-800 p-6 group hover:border-zinc-700 transition-all duration-300">
      <div className="absolute top-0 right-0 w-32 h-32 opacity-10">
        <div className={`w-full h-full bg-gradient-to-br ${colors[color]} blur-2xl`} />
      </div>
      
      <div className="relative">
        <div className="flex items-center justify-between mb-4">
          <div className={`w-12 h-12 bg-gradient-to-br ${colors[color]} flex items-center justify-center`}>
            <Icon className="w-6 h-6 text-white" strokeWidth={1.5} />
          </div>
          {trend && (
            <span className="flex items-center gap-1 text-xs text-emerald-400">
              <TrendingUp className="w-3 h-3" />
              {trend}
            </span>
          )}
        </div>
        
        <p className="text-zinc-400 text-xs uppercase tracking-wider mb-1">{title}</p>
        <p className="text-3xl font-bold text-white font-['Chakra_Petch']">{value}</p>
      </div>
    </div>
  );
};

// ==================== DASHBOARD ====================
const Dashboard = () => {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStats();
  }, []);

  const fetchStats = async () => {
    try {
      const response = await axios.get(`${API}/stats`);
      setStats(response.data);
    } catch (error) {
      console.error("Error fetching stats:", error);
    } finally {
      setLoading(false);
    }
  };

  const gameChartData = stats?.games_by_type 
    ? Object.entries(stats.games_by_type).map(([name, value]) => ({
        name: name.charAt(0).toUpperCase() + name.slice(1),
        value
      }))
    : [];

  const COLORS = ['#D946EF', '#06B6D4', '#FACC15', '#10B981', '#EF4444'];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <RefreshCw className="w-8 h-8 text-fuchsia-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="dashboard">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-white font-['Chakra_Petch'] uppercase tracking-tight">
            Dashboard
          </h1>
          <p className="text-zinc-400 text-sm mt-1">Статистика игрового бота</p>
        </div>
        <button 
          onClick={fetchStats}
          className="flex items-center gap-2 px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm transition-colors"
          data-testid="refresh-stats-btn"
        >
          <RefreshCw className="w-4 h-4" />
          Обновить
        </button>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard 
          title="Всего игроков" 
          value={stats?.total_users || 0} 
          icon={Users} 
          color="fuchsia"
          trend="+12%"
        />
        <StatCard 
          title="Всего игр" 
          value={stats?.total_games || 0} 
          icon={Gamepad2} 
          color="cyan"
        />
        <StatCard 
          title="Активны сегодня" 
          value={stats?.active_today || 0} 
          icon={Zap} 
          color="amber"
        />
        <StatCard 
          title="Типов игр" 
          value={Object.keys(stats?.games_by_type || {}).length || 5} 
          icon={Target} 
          color="emerald"
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Pie Chart */}
        <div className="bg-zinc-900 border border-zinc-800 p-6">
          <h3 className="text-lg font-bold text-white mb-4 font-['Chakra_Petch'] uppercase">
            Игры по типам
          </h3>
          {gameChartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={gameChartData}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={100}
                  paddingAngle={5}
                  dataKey="value"
                >
                  {gameChartData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip 
                  contentStyle={{ 
                    backgroundColor: '#18181B', 
                    border: '1px solid #27272A',
                    borderRadius: 0
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[300px] flex items-center justify-center text-zinc-500">
              Нет данных для отображения
            </div>
          )}
          <div className="flex flex-wrap gap-4 mt-4 justify-center">
            {gameChartData.map((item, index) => (
              <div key={item.name} className="flex items-center gap-2">
                <div className="w-3 h-3" style={{ backgroundColor: COLORS[index % COLORS.length] }} />
                <span className="text-xs text-zinc-400">{item.name}: {item.value}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Bar Chart */}
        <div className="bg-zinc-900 border border-zinc-800 p-6">
          <h3 className="text-lg font-bold text-white mb-4 font-['Chakra_Petch'] uppercase">
            Популярность игр
          </h3>
          {gameChartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={gameChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#27272A" />
                <XAxis dataKey="name" stroke="#71717A" fontSize={12} />
                <YAxis stroke="#71717A" fontSize={12} />
                <Tooltip 
                  contentStyle={{ 
                    backgroundColor: '#18181B', 
                    border: '1px solid #27272A',
                    borderRadius: 0
                  }}
                />
                <Bar dataKey="value" fill="#D946EF" />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[300px] flex items-center justify-center text-zinc-500">
              Нет данных для отображения
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// ==================== LEADERBOARD ====================
const Leaderboard = () => {
  const [leaders, setLeaders] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchLeaderboard();
  }, []);

  const fetchLeaderboard = async () => {
    try {
      const response = await axios.get(`${API}/leaderboard?limit=20`);
      setLeaders(response.data.leaderboard || []);
    } catch (error) {
      console.error("Error fetching leaderboard:", error);
    } finally {
      setLoading(false);
    }
  };

  const getMedal = (index) => {
    if (index === 0) return "🥇";
    if (index === 1) return "🥈";
    if (index === 2) return "🥉";
    return `#${index + 1}`;
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <RefreshCw className="w-8 h-8 text-fuchsia-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="leaderboard-page">
      <div>
        <h1 className="text-3xl font-bold text-white font-['Chakra_Petch'] uppercase tracking-tight">
          Таблица лидеров
        </h1>
        <p className="text-zinc-400 text-sm mt-1">Топ игроков по очкам</p>
      </div>

      <div className="bg-zinc-900 border border-zinc-800 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-zinc-800 bg-zinc-900/50">
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Место</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Игрок</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Очки</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Игр</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Побед</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800">
            {leaders.length > 0 ? leaders.map((user, index) => (
              <tr 
                key={user.id || index} 
                className={`hover:bg-zinc-800/50 transition-colors ${index < 3 ? 'bg-zinc-800/30' : ''}`}
              >
                <td className="px-6 py-4 whitespace-nowrap">
                  <span className={`text-2xl ${index < 3 ? 'animate-float' : ''}`}>
                    {getMedal(index)}
                  </span>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-gradient-to-br from-fuchsia-600 to-purple-600 flex items-center justify-center text-white font-bold">
                      {(user.first_name || user.username || 'U')[0].toUpperCase()}
                    </div>
                    <div>
                      <p className="text-white font-medium">{user.first_name || user.username || 'Игрок'}</p>
                      {user.username && <p className="text-xs text-zinc-500">@{user.username}</p>}
                    </div>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <span className="text-fuchsia-400 font-bold font-['Chakra_Petch']">{user.total_score || 0}</span>
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-zinc-400">{user.games_played || 0}</td>
                <td className="px-6 py-4 whitespace-nowrap text-emerald-400">{user.wins || 0}</td>
              </tr>
            )) : (
              <tr>
                <td colSpan={5} className="px-6 py-12 text-center text-zinc-500">
                  Пока нет игроков
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

// ==================== GAMES MANAGEMENT ====================
const GamesPage = () => {
  const [games, setGames] = useState([]);
  const [loading, setLoading] = useState(true);

  const gameIcons = {
    quiz: "🎯",
    guess: "🔢",
    rpg: "⚔️",
    blackjack: "🃏",
    tictactoe: "❌",
    slots: "🎰",
    dice: "🎲",
    riddle: "🧩",
    hangman: "📝",
    rps: "🪨",
    math: "🧮",
    emoji_movie: "🎬",
    truefalse: "✅"
  };

  const gameNames = {
    quiz: "Викторина",
    guess: "Угадай число",
    rpg: "RPG Приключение",
    blackjack: "Блэкджек",
    tictactoe: "Крестики-нолики",
    slots: "Слоты",
    dice: "Кости",
    riddle: "Загадки",
    hangman: "Виселица",
    rps: "Камень-ножницы",
    math: "Математика",
    emoji_movie: "Угадай фильм",
    truefalse: "Правда/Ложь"
  };

  useEffect(() => {
    fetchGames();
  }, []);

  const fetchGames = async () => {
    try {
      const response = await axios.get(`${API}/game-configs`);
      setGames(response.data.configs || []);
    } catch (error) {
      console.error("Error fetching games:", error);
    } finally {
      setLoading(false);
    }
  };

  const toggleGame = async (gameType, currentEnabled) => {
    try {
      await axios.put(`${API}/game-configs`, {
        game_type: gameType,
        enabled: !currentEnabled
      });
      setGames(games.map(g => 
        g.game_type === gameType ? { ...g, enabled: !currentEnabled } : g
      ));
    } catch (error) {
      console.error("Error toggling game:", error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <RefreshCw className="w-8 h-8 text-fuchsia-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="games-page">
      <div>
        <h1 className="text-3xl font-bold text-white font-['Chakra_Petch'] uppercase tracking-tight">
          Управление играми
        </h1>
        <p className="text-zinc-400 text-sm mt-1">Включение и отключение игр</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {games.map((game) => (
          <div 
            key={game.game_type}
            className={`
              bg-zinc-900 border p-6 transition-all duration-300
              ${game.enabled ? 'border-fuchsia-500/50 shadow-[0_0_20px_-10px_rgba(217,70,239,0.5)]' : 'border-zinc-800 opacity-60'}
            `}
          >
            <div className="flex items-center justify-between mb-4">
              <span className="text-4xl">{gameIcons[game.game_type] || "🎮"}</span>
              <button
                onClick={() => toggleGame(game.game_type, game.enabled)}
                className="focus:outline-none"
                data-testid={`toggle-${game.game_type}`}
              >
                {game.enabled ? (
                  <ToggleRight className="w-10 h-10 text-fuchsia-500" />
                ) : (
                  <ToggleLeft className="w-10 h-10 text-zinc-600" />
                )}
              </button>
            </div>
            <h3 className="text-lg font-bold text-white font-['Chakra_Petch']">
              {gameNames[game.game_type] || game.game_type}
            </h3>
            <p className="text-sm text-zinc-400 mt-1">
              {game.enabled ? "Активна" : "Отключена"}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
};

// ==================== USERS PAGE ====================
const UsersPage = () => {
  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchUsers();
  }, []);

  const fetchUsers = async () => {
    try {
      const response = await axios.get(`${API}/users?limit=50`);
      setUsers(response.data.users || []);
      setTotal(response.data.total || 0);
    } catch (error) {
      console.error("Error fetching users:", error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <RefreshCw className="w-8 h-8 text-fuchsia-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="users-page">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-white font-['Chakra_Petch'] uppercase tracking-tight">
            Игроки
          </h1>
          <p className="text-zinc-400 text-sm mt-1">Всего: {total}</p>
        </div>
      </div>

      <div className="bg-zinc-900 border border-zinc-800 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-zinc-800 bg-zinc-900/50">
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Игрок</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Telegram ID</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Очки</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Игр</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Последняя активность</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800">
            {users.length > 0 ? users.map((user, index) => (
              <tr key={user.id || index} className="hover:bg-zinc-800/50 transition-colors">
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-gradient-to-br from-cyan-500 to-blue-600 flex items-center justify-center text-white font-bold">
                      {(user.first_name || user.username || 'U')[0].toUpperCase()}
                    </div>
                    <div>
                      <p className="text-white font-medium">{user.first_name || 'Без имени'}</p>
                      {user.username && <p className="text-xs text-zinc-500">@{user.username}</p>}
                    </div>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-zinc-400 font-mono text-sm">
                  {user.telegram_id}
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <span className="text-fuchsia-400 font-bold">{user.total_score || 0}</span>
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-zinc-400">{user.games_played || 0}</td>
                <td className="px-6 py-4 whitespace-nowrap text-zinc-500 text-sm">
                  {user.last_active ? new Date(user.last_active).toLocaleDateString('ru-RU') : '-'}
                </td>
              </tr>
            )) : (
              <tr>
                <td colSpan={5} className="px-6 py-12 text-center text-zinc-500">
                  Пока нет игроков
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

// ==================== HISTORY PAGE ====================
const HistoryPage = () => {
  const [history, setHistory] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  const gameIcons = {
    quiz: "🎯",
    guess: "🔢",
    rpg: "⚔️",
    blackjack: "🃏",
    tictactoe: "❌",
    slots: "🎰",
    dice: "🎲",
    riddle: "🧩",
    hangman: "📝",
    rps: "🪨",
    math: "🧮",
    emoji_movie: "🎬",
    truefalse: "✅"
  };

  useEffect(() => {
    fetchHistory();
  }, []);

  const fetchHistory = async () => {
    try {
      const response = await axios.get(`${API}/history?limit=100`);
      setHistory(response.data.history || []);
      setTotal(response.data.total || 0);
    } catch (error) {
      console.error("Error fetching history:", error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <RefreshCw className="w-8 h-8 text-fuchsia-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="history-page">
      <div>
        <h1 className="text-3xl font-bold text-white font-['Chakra_Petch'] uppercase tracking-tight">
          История игр
        </h1>
        <p className="text-zinc-400 text-sm mt-1">Всего игр: {total}</p>
      </div>

      <div className="bg-zinc-900 border border-zinc-800 overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-zinc-800 bg-zinc-900/50">
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Игра</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Игрок</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Результат</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Очки</th>
              <th className="px-6 py-4 text-left text-xs font-medium text-zinc-400 uppercase tracking-wider">Дата</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800">
            {history.length > 0 ? history.map((game, index) => {
              const playerInfo = game.player_info?.[0];
              return (
                <tr key={game.id || index} className="hover:bg-zinc-800/50 transition-colors">
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div className="flex items-center gap-3">
                      <span className="text-2xl">{gameIcons[game.game_type] || "🎮"}</span>
                      <span className="text-white capitalize">{game.game_type}</span>
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    {playerInfo ? (
                      <span className="text-zinc-300">{playerInfo.first_name || playerInfo.username || 'Игрок'}</span>
                    ) : (
                      <span className="text-zinc-500">ID: {game.player1_id}</span>
                    )}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    {game.winner_id ? (
                      <span className="px-2 py-1 bg-emerald-500/20 text-emerald-400 text-xs uppercase tracking-wider">
                        Победа
                      </span>
                    ) : (
                      <span className="px-2 py-1 bg-zinc-700/50 text-zinc-400 text-xs uppercase tracking-wider">
                        Проигрыш
                      </span>
                    )}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className={`font-bold ${game.score > 0 ? 'text-fuchsia-400' : 'text-zinc-500'}`}>
                      +{game.score || 0}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-zinc-500 text-sm">
                    {game.created_at ? new Date(game.created_at).toLocaleString('ru-RU') : '-'}
                  </td>
                </tr>
              );
            }) : (
              <tr>
                <td colSpan={5} className="px-6 py-12 text-center text-zinc-500">
                  Пока нет истории игр
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

// ==================== SETTINGS PAGE ====================
const SettingsPage = () => {
  return (
    <div className="space-y-6" data-testid="settings-page">
      <div>
        <h1 className="text-3xl font-bold text-white font-['Chakra_Petch'] uppercase tracking-tight">
          Настройки
        </h1>
        <p className="text-zinc-400 text-sm mt-1">Конфигурация бота</p>
      </div>

      <div className="grid gap-6">
        {/* Bot Info */}
        <div className="bg-zinc-900 border border-zinc-800 p-6">
          <h3 className="text-lg font-bold text-white mb-4 font-['Chakra_Petch'] uppercase">
            Информация о боте
          </h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between py-3 border-b border-zinc-800">
              <span className="text-zinc-400">Статус</span>
              <span className="flex items-center gap-2 text-emerald-400">
                <div className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse" />
                Онлайн
              </span>
            </div>
            <div className="flex items-center justify-between py-3 border-b border-zinc-800">
              <span className="text-zinc-400">Telegram Bot</span>
              <span className="text-white">@your_game_bot</span>
            </div>
            <div className="flex items-center justify-between py-3 border-b border-zinc-800">
              <span className="text-zinc-400">Доступные игры</span>
              <span className="text-white">13 игр</span>
            </div>
            <div className="flex items-center justify-between py-3 border-b border-zinc-800">
              <span className="text-zinc-400">Туториалы</span>
              <span className="text-emerald-400">Автоматические для новичков</span>
            </div>
          </div>
        </div>

        {/* Commands */}
        <div className="bg-zinc-900 border border-zinc-800 p-6">
          <h3 className="text-lg font-bold text-white mb-4 font-['Chakra_Petch'] uppercase">
            Команды бота
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 font-mono text-sm">
            <div className="space-y-2">
              <p className="text-zinc-500 uppercase text-xs mb-2">Основные</p>
              <div className="flex gap-4">
                <code className="text-fuchsia-400">/start</code>
                <span className="text-zinc-400">- Главное меню</span>
              </div>
              <div className="flex gap-4">
                <code className="text-fuchsia-400">/help</code>
                <span className="text-zinc-400">- Справка</span>
              </div>
              <div className="flex gap-4">
                <code className="text-fuchsia-400">/profile</code>
                <span className="text-zinc-400">- Профиль</span>
              </div>
              <div className="flex gap-4">
                <code className="text-fuchsia-400">/leaderboard</code>
                <span className="text-zinc-400">- Лидеры</span>
              </div>
            </div>
            <div className="space-y-2">
              <p className="text-zinc-500 uppercase text-xs mb-2">Классика</p>
              <div className="flex gap-4">
                <code className="text-cyan-400">/quiz</code>
                <span className="text-zinc-400">- Викторина</span>
              </div>
              <div className="flex gap-4">
                <code className="text-cyan-400">/guess</code>
                <span className="text-zinc-400">- Угадай число</span>
              </div>
              <div className="flex gap-4">
                <code className="text-cyan-400">/rpg</code>
                <span className="text-zinc-400">- RPG</span>
              </div>
              <div className="flex gap-4">
                <code className="text-cyan-400">/blackjack</code>
                <span className="text-zinc-400">- Блэкджек</span>
              </div>
              <div className="flex gap-4">
                <code className="text-cyan-400">/tictactoe</code>
                <span className="text-zinc-400">- Крестики-нолики</span>
              </div>
            </div>
            <div className="space-y-2">
              <p className="text-zinc-500 uppercase text-xs mb-2">Казино</p>
              <div className="flex gap-4">
                <code className="text-amber-400">/slots</code>
                <span className="text-zinc-400">- Слоты</span>
              </div>
              <div className="flex gap-4">
                <code className="text-amber-400">/dice</code>
                <span className="text-zinc-400">- Кости</span>
              </div>
            </div>
            <div className="space-y-2">
              <p className="text-zinc-500 uppercase text-xs mb-2">Головоломки</p>
              <div className="flex gap-4">
                <code className="text-emerald-400">/riddle</code>
                <span className="text-zinc-400">- Загадки</span>
              </div>
              <div className="flex gap-4">
                <code className="text-emerald-400">/hangman</code>
                <span className="text-zinc-400">- Виселица</span>
              </div>
              <div className="flex gap-4">
                <code className="text-emerald-400">/math</code>
                <span className="text-zinc-400">- Математика</span>
              </div>
              <div className="flex gap-4">
                <code className="text-emerald-400">/movie</code>
                <span className="text-zinc-400">- Угадай фильм</span>
              </div>
              <div className="flex gap-4">
                <code className="text-emerald-400">/truefalse</code>
                <span className="text-zinc-400">- Правда/Ложь</span>
              </div>
            </div>
            <div className="space-y-2">
              <p className="text-zinc-500 uppercase text-xs mb-2">Развлечения</p>
              <div className="flex gap-4">
                <code className="text-pink-400">/rps</code>
                <span className="text-zinc-400">- Камень-ножницы</span>
              </div>
              <div className="flex gap-4">
                <code className="text-pink-400">/magicball</code>
                <span className="text-zinc-400">- Магический шар</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

// ==================== MAIN APP ====================
function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="App scanlines">
      <BrowserRouter>
        <div className="flex min-h-screen bg-[#09090B]">
          <Sidebar isOpen={sidebarOpen} setIsOpen={setSidebarOpen} />
          
          <main className="flex-1 min-h-screen">
            {/* Mobile Header */}
            <header className="md:hidden sticky top-0 z-30 bg-zinc-950/80 backdrop-blur-md border-b border-zinc-800 px-4 py-3">
              <div className="flex items-center justify-between">
                <button 
                  onClick={() => setSidebarOpen(true)}
                  className="p-2 text-zinc-400 hover:text-white"
                  data-testid="mobile-menu-btn"
                >
                  <Menu className="w-6 h-6" />
                </button>
                <div className="flex items-center gap-2">
                  <Bot className="w-6 h-6 text-fuchsia-500" />
                  <span className="font-bold text-white font-['Chakra_Petch']">GAME BOT</span>
                </div>
                <div className="w-10" />
              </div>
            </header>

            {/* Content */}
            <div className="p-4 md:p-8">
              <Routes>
                <Route path="/" element={<Dashboard />} />
                <Route path="/leaderboard" element={<Leaderboard />} />
                <Route path="/games" element={<GamesPage />} />
                <Route path="/users" element={<UsersPage />} />
                <Route path="/history" element={<HistoryPage />} />
                <Route path="/settings" element={<SettingsPage />} />
              </Routes>
            </div>
          </main>
        </div>
      </BrowserRouter>
    </div>
  );
}

export default App;
