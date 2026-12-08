module engine_019dc9 (
    input clk,
    input rst_n,
    input en,
    input load,
    input [7:0] din,
    output reg [7:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 8'd115;
    else if (load) q <= din;
    else if (en) q <= {q[6:0], q[7]} ^ ({8{q[7]}} & 8'b10001100);
  end
endmodule
