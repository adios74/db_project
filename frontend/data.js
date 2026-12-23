const shop = {
  address: "Москва, ул. Мебельная, 12",
  hours: "Ежедневно, 10:00–20:00",
  phone: "+7 (495) 000-00-00",
  email: "hello@tumba-yumba.example",
  deliveryFee: null
};
let categories = {};
let products = [];

function photo(id) {
  return `https://images.unsplash.com/photo-${id}?auto=format&fit=crop&w=900&q=85`;
}

const categoryPhotos = {
  sofas: "/images/products/sofas.jpg",
  armchairs: "/images/products/armchairs.jpg",
  tables: "/images/products/tables.jpg",
  chairs: "/images/products/chairs.jpg"
};
