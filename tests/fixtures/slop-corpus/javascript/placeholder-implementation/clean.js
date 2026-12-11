export async function getWeather(client, city) {
  const response = await client.get(`/weather/${encodeURIComponent(city)}`);
  return { city, temperature: response.temp, condition: response.summary };
}

export async function processPayment(gateway, amount) {
  const charge = await gateway.charge({ amount });
  return { success: charge.status === "succeeded", transactionId: charge.id };
}
