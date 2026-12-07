const shop = {
  address: "Москва, ул. Мебельная, 12",
  hours: "Ежедневно, 10:00–20:00",
  phone: "+7 (495) 000-00-00",
  email: "hello@tumba-yumba.example",
  deliveryFee: 1490
};

const categories = {
  sofas: "Диваны",
  armchairs: "Кресла",
  tables: "Столы",
  chairs: "Стулья"
};

function photo(id, width = 900) {
  return `https://images.unsplash.com/photo-${id}?auto=format&fit=crop&w=${width}&q=85`;
}

const heroImage = photo("1600210492486-724fe5c67fb0", 1200);
const shopImage = photo("1600607687920-4e2a09cf159d");

const products = [
  {
    id: 101, category: "sofas", name: "Диван «Мох»", price: 54900, stock: 5,
    image: photo("1555041469-a586c61ea9bc"),
    description: "Трёхместный диван с глубоким сиденьем и мягкими подушками спинки."
  },
  {
    id: 102, category: "armchairs", name: "Кресло «Облако»", price: 22900, stock: 4,
    image: photo("1567538096630-e0c55bd6374c"),
    description: "Мягкое кресло с округлой спинкой и обивкой молочного цвета."
  },
  {
    id: 103, category: "tables", name: "Стол «Терра»", price: 28900, stock: 3,
    image: photo("1577140917170-285929fb55b7"),
    description: "Деревянный обеденный стол для четырёх человек."
  },
  {
    id: 104, category: "sofas", name: "Диван «Лён»", price: 59900, stock: 2,
    image: photo("1493663284031-b7e3aefcae8e"),
    description: "Диван со стёганой спинкой и светло-серой обивкой."
  },
  {
    id: 105, category: "chairs", name: "Стул «Тон»", price: 11900, stock: 8,
    image: photo("1598300056393-4aac492f4344"),
    description: "Компактный стул с мягким сиденьем и спинкой."
  },
  {
    id: 106, category: "tables", name: "Стол «Круг»", price: 23900, stock: 0,
    image: photo("1533090481720-856c6e3c1fdc"),
    description: "Круглый стол на деревянных ножках для небольшой кухни."
  },
  {
    id: 107, category: "tables", name: "Столик «Утро»", price: 7900, stock: 6,
    image: photo("1499933374294-4584851497cc"),
    description: "Небольшой круглый столик для книги или настольной лампы."
  },
  {
    id: 108, category: "chairs", name: "Табурет «Брус»", price: 5900, stock: 7,
    image: photo("1503602642458-232111445657"),
    description: "Лёгкий деревянный табурет с выемкой для переноски."
  }
];

function createMockOrder(method, total) {
  return { number: String(Date.now()).slice(-7), method, total };
}