module unit_ada6f4 (
    input clk,
    input rst_n,
    input en,
    input load,
    input [8:0] din,
    output reg [8:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 9'd342;
    else if (load) q <= din;
    else if (en) q <= {q[7:0], q[8]} ^ ({9{q[8]}} & 9'b000001000);
  end
endmodule
