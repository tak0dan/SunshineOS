.pragma library
// Slideshow texts per language: L(english, locale) returns the translation for the installer language, or the English text itself.
var T = {
 "Cancel is off while the installation writes to your disk: stopping half way would leave an unusable system. Please wait until it ends.": {
  "uk": "Скасування вимкнено, поки інсталяція записує дані на диск: зупинка посередині залишить систему непридатною. Будь ласка, дочекайтеся завершення.",
  "es": "Cancelar está desactivado mientras la instalación escribe en tu disco: detenerla a medias dejaría un sistema inutilizable. Espera a que termine.",
  "fr": "L’annulation est désactivée pendant que l’installation écrit sur votre disque : l’arrêter à mi-chemin laisserait un système inutilisable. Veuillez attendre la fin."
 },
 "Welcome to Sunshine OS": {
  "uk": "Ласкаво просимо до Sunshine OS",
  "es": "Te damos la bienvenida a Sunshine OS",
  "fr": "Bienvenue dans Sunshine OS"
 },
 "A friendly start with everything you need.": {
  "uk": "Дружній початок з усім, що вам потрібно.",
  "es": "Un comienzo amable con todo lo que necesitas.",
  "fr": "Un départ convivial avec tout ce qu’il vous faut."
 },
 "Get apps in one click": {
  "uk": "Програми в один клік",
  "es": "Obtén aplicaciones con un clic",
  "fr": "Des applications en un clic"
 },
 "Open \"Get apps\" to browse and install programs.\nUpdates are one button: \"Update System\".": {
  "uk": "Відкрийте «Get apps», щоб переглядати й встановлювати програми.\nОновлення — одна кнопка: «Update System».",
  "es": "Abre «Get apps» para explorar e instalar programas.\nLas actualizaciones son un solo botón: «Update System».",
  "fr": "Ouvrez « Get apps » pour parcourir et installer des programmes.\nLes mises à jour tiennent en un bouton : « Update System »."
 },
 "Restore points": {
  "uk": "Точки відновлення",
  "es": "Puntos de restauración",
  "fr": "Points de restauration"
 },
 "Something went wrong? Roll the system back\nto an earlier day from Sunshine Welcome.": {
  "uk": "Щось пішло не так? Поверніть систему\nна попередній день у Sunshine Welcome.",
  "es": "¿Algo salió mal? Devuelve el sistema\na un día anterior desde Sunshine Welcome.",
  "fr": "Un problème ? Ramenez le système\nà un jour antérieur depuis Sunshine Welcome."
 },
 "No network? You can still install": {
  "uk": "Немає мережі? Встановлювати все одно можна",
  "es": "¿Sin red? Aun así puedes instalar",
  "fr": "Pas de réseau ? Vous pouvez quand même installer"
 },
 "Newer packages, AUR apps and extra drivers come later,\nwith your first \"Update System\" online.": {
  "uk": "Новіші пакети, програми з AUR і додаткові драйвери з’являться пізніше,\nпід час першого «Update System» онлайн.",
  "es": "Los paquetes más nuevos, las aplicaciones del AUR y los controladores extra llegan después,\ncon tu primer «Update System» en línea.",
  "fr": "Les paquets plus récents, les applications AUR et les pilotes supplémentaires arrivent plus tard,\navec votre premier « Update System » en ligne."
 }
};

function L(text, locale) {
    var row = T[text], lang = String(locale || "en").substr(0, 2);
    return row && row[lang] ? row[lang] : text;
}
