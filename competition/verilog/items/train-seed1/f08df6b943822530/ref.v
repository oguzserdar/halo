module logic_8aa87e (
    input clk,
    input rst_n,
    input en,
    output reg [3:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 4'd5;
    else if (en) q <= {q[2:0], q[3]} ^ ({4{q[3]}} & 4'b0100);
  end
endmodule
