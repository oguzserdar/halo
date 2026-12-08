module path_cc8021 (
    input clk,
    input rst_n,
    input en,
    input load,
    input [8:0] din,
    output reg [8:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 9'd117;
    else if (load) q <= din;
    else if (en) q <= {q[0], q[8:1]} ^ ({9{q[0]}} & 9'b010000000);
  end
endmodule
