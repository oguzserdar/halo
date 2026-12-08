module block_54b6af (
    input clk,
    input rst,
    input en,
    input load,
    input [5:0] din,
    output reg [5:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 6'd8;
    else if (load) q <= din;
    else if (en) q <= {q[4:0], q[5]} ^ ({6{q[5]}} & 6'b001110);
  end
endmodule
