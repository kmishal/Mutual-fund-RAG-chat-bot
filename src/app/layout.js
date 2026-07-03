import "./globals.css";

export const metadata = {
  title: "Mutual Funds RAG Chatbot",
  description: "Source-grounded mutual fund information chatbot",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
