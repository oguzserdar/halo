module block_82abf6 (
    input clk,
    input rst_n,
    input en,
    output reg [5:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 6'd13;
    else if (en) q <= {q[4:0], q[5]} ^ ({6{q[5]}} & 6'b001000);
  end
endmodule
