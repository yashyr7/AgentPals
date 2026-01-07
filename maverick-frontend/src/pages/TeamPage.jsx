import Footer from "../components/Footer";
import TopNavBar from "../components/TopNavBar";

function TeamPage() {
  const teamMembers = [
    {
      name: "Tushar Ranjan",
      role: "Founding Engineer",
      image: "/assets/images/tushar.jpg?height=400&width=400",
    },
    {
      name: "Utkarsh Anand",
      role: "Founding Engineer",
      image: "/assets/images/utkarsh.png?height=400&width=400",
    },
    {
      name: "Yash Rathore",
      role: "Founding Engineer",
      image: "/assets/images/yash.png?height=400&width=400",
    },
  ];

  return (
    <div className="flex flex-col min-h-screen bg-black text-white">
      <TopNavBar />
      <main className="flex-1 container mx-auto px-4 py-16">
        <h1 className="text-4xl font-sans font-bold text-center mb-12 text-[#2C6EC3]">
          Meet Our Team
        </h1>
        <div className="flex justify-center">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 justify-items-center">
            {teamMembers.map((member, index) => (
              <div
                key={index}
                className="bg-[#1A1A1A] rounded-lg overflow-hidden shadow-lg transition-transform hover:scale-105 w-full max-w-sm"
              >
                <img
                  src={member.image}
                  alt={member.name}
                  className="w-full h-64 object-cover"
                />
                <div className="p-6">
                  <h2 className="text-2xl font-semibold mb-2">{member.name}</h2>
                  <p className="text-blue-400 mb-4">{member.role}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}

export default TeamPage;
